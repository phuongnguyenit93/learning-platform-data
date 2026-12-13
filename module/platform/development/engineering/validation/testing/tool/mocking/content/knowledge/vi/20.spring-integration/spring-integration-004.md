# Tương thích và lộ trình thay đổi annotation theo Spring Boot, Spring Framework

## 1. Vì sao một annotation Mockito đang dùng bỗng bị cảnh báo?

Một dự án Spring Boot có thể đã viết hàng trăm test:

~~~java
@SpringBootTest
class QuoteServiceTest {
    @MockBean
    private CatalogClient catalog;
}
~~~

Khi nâng cấp Spring Boot, IDE bắt đầu cảnh báo `@MockBean` đã deprecated. Nếu chuyển tiếp lên Spring Boot 4, import cũ không còn tồn tại. Một lập trình viên đổi vội `@MockBean` thành `@Mock`; test biên dịch nhưng service trong Spring `ApplicationContext` lại dùng bean khác, không phải mock vừa khai báo.

Vấn đề nằm ở việc **annotation có hai nhiệm vụ khác nhau**:

- **Mockito thuần:** tạo một test double trong test instance, ví dụ `@Mock` do `MockitoExtension` khởi tạo.
- **Spring TestContext:** thay thế hoặc bao bọc một **bean trong ApplicationContext**, để các component do Spring tạo được inject đúng mock hoặc spy.

Từ **Spring Framework 6.2**, Spring TestContext có `@MockitoBean` và `@MockitoSpyBean`. Spring Boot 3.4 đánh dấu `@MockBean` và `@SpyBean` của Boot là **deprecated**, Spring Boot 4.0 **loại bỏ** hai annotation cũ. Đây là một thay đổi cần hiểu về **package, phạm vi bean, phiên bản và hành vi**, không chỉ tìm-và-thay tên.

Bài thuộc chương **Kết hợp Spring** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Mục tiêu module là thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher tới verify và ArgumentCaptor; phân biệt mock, stub, fake, spy; kiểm tra tương tác vừa đủ để test bền khi refactor. Bài này chỉ tập trung vào **tương thích và lộ trình thay đổi annotation khi tích hợp Mockito với Spring Boot/Spring Framework**.

Sau bài học, bạn có thể:

1. Xác định phiên bản Spring Boot/Framework nào có hoặc không có các annotation bean-mocking.
2. Phân biệt `@Mock`, `@Spy`, `@MockBean`, `@SpyBean`, `@MockitoBean` và `@MockitoSpyBean`.
3. Di chuyển import và cách khai báo bean mock từ Boot 3.x sang Framework 6.2+.
4. Hiểu `REPLACE_OR_CREATE`, `enforceOverride`, bean qualifier và yêu cầu tồn tại bean đối với spy.
5. Chuyển annotation đặt trên `@Configuration` sang vị trí Spring TestContext hỗ trợ.
6. Giữ test nhanh khi không cần Spring Context và tránh thổi phồng số lượng context.
7. Nhận diện rủi ro với Spring AOP proxy, scope bean, reset và test chạy song song.
8. Lập lộ trình migration từng bước thay vì thay chữ hàng loạt.

> **Mốc tham chiếu tài liệu:** các thay đổi được trình bày theo Spring Framework 6.1, 6.2, 7.0/7.1 và Spring Boot 3.3, 3.4, 3.5, 4.0–4.2. Hãy đối chiếu tài liệu đúng nhánh phiên bản mà dự án quản lý; không giả định bản mới nhất là bản đang được triển khai.

## 2. Bản đồ phiên bản: ai cung cấp annotation nào?

Bảng dưới mô tả những tổ hợp **thường được quản lý bằng dependency management của Spring Boot**, không phải lời khuyên phối tùy ý các phiên bản Spring.

| Nhánh Spring Boot | Nhánh Spring Framework thông thường | `@MockBean` / `@SpyBean` của Boot | `@MockitoBean` / `@MockitoSpyBean` của Framework | Hành động hợp lý |
| --- | --- | --- | --- | --- |
| **3.3.x** | **6.1.x** | Có, chưa có cảnh báo deprecation từ Boot 3.4 | **Chưa có** | Giữ annotation Boot hoặc viết unit test Mockito thuần; không đổi import sang annotation chưa tồn tại |
| **3.4.x** | **6.2.x** | Có nhưng **deprecated từ 3.4.0** | Có, được giới thiệu từ Framework 6.2 | Bắt đầu chuyển các test sang annotation Framework |
| **3.5.x** | **6.2.x** | Còn để hỗ trợ chuyển đổi, vẫn deprecated | Có | Hoàn tất migration trước khi nâng major |
| **4.0.x / 4.1.x** | **7.0.x** | **Đã bị loại bỏ** | Có | Dùng annotation Framework; xem cả migration guide Boot 4 |
| **4.2.x** | **7.1.x** | Không dùng annotation Boot đã bị loại bỏ | Có | Giữ annotation Framework và kiểm tra các API mới theo tài liệu 7.1 |

Nguồn chính thức:

- [Spring Boot 3.4 API — `@MockBean` deprecated từ 3.4](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html).
- [Spring Framework 6.2.0 API — `@MockitoBean`, Since 6.2](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html).
- [Spring Boot 4.0 Migration Guide — loại bỏ `@MockBean`/`@SpyBean`](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide).
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html).

### 2.1. “Deprecated” khác “removed”

**Deprecated:** mã có thể vẫn biên dịch và chạy, nhưng compiler/IDE đưa ra tín hiệu cần thay thế, và API có thể sẽ bị bỏ.

**Removed:** import hoặc symbol cũ không còn trong bản thư viện mục tiêu; test không biên dịch nếu tiếp tục dùng.

Trong Spring Boot 3.4/3.5:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;
~~~

là API **cũ, deprecated**.

Trong Spring Boot 4.x, không tiếp tục dùng hai import đó. Thay thế chính:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
~~~

Cần nhớ: annotation mới thuộc **Spring Framework, module spring-test**, không thuộc package `org.springframework.boot.test.mock.mockito`.

### 2.2. Không tự nâng riêng spring-test để “lấy annotation mới”

Spring Boot quản lý một tập dependency đồng bộ. Nếu dự án Boot 3.3 / Framework 6.1 cố ghi đè riêng `spring-test` lên 6.2 chỉ để import `@MockitoBean`, có nguy cơ lệch API giữa `spring-core`, `spring-context`, `spring-test` và các component khác.

**Lộ trình an toàn:** nâng Spring Boot lên nhánh có Framework 6.2 theo BOM hoặc dependency management của Boot, rồi chuyển annotation. Nếu dự án phải ở Boot 3.3, tiếp tục dùng annotation tương thích của nhánh đó hoặc test Mockito thuần.

## 3. Ba tầng khác nhau: Mockito, Spring TestContext, Spring Boot

~~~mermaid
flowchart TB
    T["JUnit Test"] --> D{"Có cần ApplicationContext?"}
    D -- "Không" --> M["MockitoExtension + @Mock + SUT thật"]
    D -- "Có" --> S["Spring TestContext / Spring Boot Test"]
    S --> B{"Đang dùng Spring Framework phiên bản nào?"}
    B -- "6.1 hoặc cũ hơn" --> O["Spring Boot @MockBean / @SpyBean nếu nhánh hỗ trợ"]
    B -- "6.2 hoặc 7.x" --> N["@MockitoBean / @MockitoSpyBean từ spring-test"]
    N --> C["Thay/bao bean trong ApplicationContext test"]
    O --> C
    M --> E["Không cần nạp Spring Context"]
    C --> F["Spring inject mock/spy vào SUT bean"]
~~~

**Mockito thuần**:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderUnitTest {
    @Mock PaymentGateway paymentGateway;
}
~~~

Mock thuộc đối tượng test. Bạn phải chủ động truyền nó vào constructor của SUT; không tự động thay bean trong Spring.

**Spring TestContext**:

~~~java
@SpringJUnitConfig(TestConfig.class)
class OrderSpringTest {
    @MockitoBean PaymentGateway paymentGateway;
}
~~~

Annotation được cơ sở hạ tầng Spring TestContext xử lý. Nó tạo/ghi đè bean trong `ApplicationContext` của test, nên Spring có thể inject nó vào các service khác.

**Spring Boot Test**:

~~~java
@SpringBootTest
class OrderBootTest {
    @MockitoBean PaymentGateway paymentGateway;
}
~~~

`@SpringBootTest` tạo Spring application context theo Boot, còn `@MockitoBean` vẫn được cung cấp bởi **Spring Framework**.

### 3.1. Khi nào @Mock là lựa chọn tốt hơn?

Nếu muốn kiểm tra một service chỉ dùng constructor injection và không cần properties, transaction, auto-configuration, AOP hay web layer, một test với `MockitoExtension`:

- Không cần khởi tạo `ApplicationContext`.
- Có quyền kiểm soát mock và fixture trực tiếp.
- Ít rủi ro context caching hay bean ambiguity.
- Thường chạy nhanh và dễ refactor hơn.

Không dùng `@MockitoBean` chỉ vì ứng dụng production được xây trên Spring Boot. Chọn nó khi điều cần kiểm tra **có liên quan wiring hoặc hành vi Spring TestContext**.

## 4. So sánh annotation cũ và mới theo mục đích

| Nhu cầu | Mockito thuần | Spring Boot 3.3 trở về trước / API cũ 3.4–3.5 | Spring Framework 6.2+ / Boot 3.4+ và 4.x |
| --- | --- | --- | --- |
| Tạo mock instance | `@Mock` | `@Mock` | `@Mock` |
| Tạo spy instance | `@Spy` | `@Spy` | `@Spy` |
| Thay một bean bằng mock trong context | Không tự thực hiện | `@MockBean` | **`@MockitoBean`** |
| Bao một bean thật bằng spy | Không tự thực hiện | `@SpyBean` | **`@MockitoSpyBean`** |
| Tạo mock bằng API | `Mockito.mock(Type.class)` | Cũng có | Cũng có |
| Override bean mà không dùng Mockito | Không thuộc Mockito | Có thể dùng test configuration | `@TestBean` (Spring TestContext) |
| Chạy SUT không mở context | `@ExtendWith(MockitoExtension.class)` | Cũng có | Cũng có |

Các annotation bean override không thay thế `when`, `thenReturn`, `doThrow`, `verify` hoặc `ArgumentCaptor`. **Mockito stubbing/verification vẫn là Mockito**, còn annotation quyết định mock nào được đưa vào Spring container.

### 4.1. Chỉ thay tên không đủ

Một test có thể đang dựa vào:

- Annotation trên **field** hay trên `@Configuration`.
- Type-level declaration với nhiều bean.
- Tên bean và `@Qualifier`.
- Việc bean đích có tồn tại thật hay không.
- `@SpyBean` trên nhiều bean cùng kiểu.
- Bean có scope đặc biệt, `FactoryBean` hoặc Spring AOP proxy.
- Context hierarchy, context cache và reset giữa các test.

Các trường hợp này cần kiểm tra **ngữ nghĩa của annotation**, không chỉ thay import.

## 5. Mốc Spring Framework 6.2.0 và các API xuất hiện sau

Một điểm dễ bỏ qua: ngay trong dòng **Framework 6.2**, khả năng khai báo annotation cũng phát triển qua các bản vá.

- **Framework 6.2.0:** `@MockitoBean` và `@MockitoSpyBean` đã tồn tại và hỗ trợ khai báo trên **field test**.
- **Framework 6.2.2 trở lên:** `@MockitoBean` có hỗ trợ `types` để khai báo tại **type-level**; các bản 6.2 về sau hỗ trợ hình thức lặp hoặc composed annotation theo Javadoc tương ứng.
- **Framework 6.2.6 trở lên:** xuất hiện thuộc tính `contextName` cho tình huống `@ContextHierarchy`.
- **Framework 7.1:** tài liệu hiện hành còn mô tả hỗ trợ annotation trên **tham số constructor test**; không mang cú pháp này về 6.2.0 nếu Javadoc nhánh đó không hỗ trợ.

Vì vậy, **ví dụ field-level** dưới đây được lựa chọn làm mẫu tương thích rộng nhất giữa Framework 6.2 đầu tiên và 7.x:

~~~java
@MockitoBean
CatalogClient catalog;
~~~

Không viết:

~~~java
// Đừng giả định dùng được trên mọi bản 6.2.0:
@MockitoBean(types = CatalogClient.class)
class QuoteTest { }
~~~

trước khi xác nhận dự án dùng Framework 6.2.2+.

Tài liệu chi tiết:

- [Javadoc `@MockitoBean` Framework 6.2.0](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html).
- [Javadoc `@MockitoBean` Framework 6.2.19](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/test/context/bean/override/mockito/MockitoBean.html).
- [Spring Framework reference — Mockito bean overrides](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html).

## 6. Trước và sau: chuyển @MockBean theo field

Ví dụ test trong Boot 3.3 hoặc code cũ ở Boot 3.4/3.5:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PriceServiceTest {
    @MockBean
    CatalogClient catalog;

    @Autowired
    QuoteService quotes;

    @Test
    void usesCatalogResponse() {
        when(catalog.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote actual = quotes.create("BOOK-1", 2);

        assertEquals(
                new Quote("BOOK-1", 2, new BigDecimal("100.00")),
                actual);
    }
}
~~~

Khi đã ở Boot 3.4+ / Framework 6.2+, thay import và annotation:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PriceServiceTest {
    @MockitoBean
    CatalogClient catalog;

    @Autowired
    QuoteService quotes;

    @Test
    void usesCatalogResponse() {
        when(catalog.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote actual = quotes.create("BOOK-1", 2);

        assertEquals(
                new Quote("BOOK-1", 2, new BigDecimal("100.00")),
                actual);
    }
}
~~~

Hai ví dụ cùng kiểm tra **SUT bean thật**. Phần khác nhau là **annotation dùng để thay catalog bean trong context test**. Tất cả `when`, `verify`, `assertEquals` của Mockito và JUnit vẫn hoạt động theo vai trò cũ.

**Ghi chú về ví dụ ngắn:** các kiểu `CatalogClient`, `QuoteService` và `Quote` sẽ được định nghĩa đầy đủ ở mục 9, để bạn có thể thực hành mà không cần tự đoán implementation.

## 7. Chuyển @SpyBean sang @MockitoSpyBean

Khi muốn giữ hành vi thật của một bean và chỉ quan sát hoặc thay một phương thức, code cũ có thể dùng:

~~~java
import org.springframework.boot.test.mock.mockito.SpyBean;

@SpyBean
PriceFormatter formatter;
~~~

Sau migration:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

@MockitoSpyBean
PriceFormatter formatter;
~~~

**Không đồng nhất spy với mock:**

- `@MockitoBean` **thay** bean bằng Mockito mock; lời gọi chưa stub thường dùng default answer của Mockito.
- `@MockitoSpyBean` **bao** một bean đang tồn tại bằng Mockito spy; lời gọi chưa stub thường chạy implementation thật.
- Spy có thể tạo I/O thật nếu bean được bao là JDBC repository, HTTP client hoặc file writer.

Khi cần stub spy mà tránh chạy phương thức thật ngay lúc setup:

~~~java
doReturn("FORMAT_FOR_TEST")
        .when(formatter)
        .format(any(BigDecimal.class));
~~~

Thận trọng với:

~~~java
when(formatter.format(any(BigDecimal.class)))
        .thenReturn("FORMAT_FOR_TEST");
~~~

trên spy: cú pháp `when(spy.realMethod())` có thể thực thi implementation thật khi đang cấu hình stubbing.

### 7.1. Điều kiện có bean sẵn là khác biệt quan trọng

`@MockitoSpyBean` cần **bean đích có sẵn** để bao bằng spy, theo chiến lược `WRAP`. Nếu context không có bean hoặc không xác định đúng một candidate, việc tạo context có thể thất bại.

Với `@MockitoBean`, hành vi mặc định có thể **thay bean đã có hoặc tạo mock bean mới nếu chưa có**, theo chiến lược `REPLACE_OR_CREATE`.

Đây là lý do migration spy không nên chỉ thực hiện bằng replace-all khi test cũ vốn dựa vào hành vi Boot tự thêm spy trong một số tình huống.

## 8. REPLACE_OR_CREATE, enforceOverride và lỗi “mock bean mồ côi”

Xét:

~~~java
@MockitoBean
CatalogClient catalog;
~~~

Framework tìm bean thuộc kiểu/qualifier tương ứng. Nếu không có, nó có thể tạo một bean mock mới. Điều này hữu ích khi một slice test thiếu collaborator cần inject.

Nhưng trong một **integration test đang kiểm tra wiring**, hành vi ấy cũng có thể che lỗi: service thật được dự kiến phụ thuộc vào bean `catalogService`, nhưng test gõ nhầm type hoặc cấu hình làm bean thật không xuất hiện; annotation lại tạo mock mới và context có thể vẫn nạp.

Muốn bắt buộc **bean đích đã tồn tại**, dùng:

~~~java
@MockitoBean(enforceOverride = true)
CatalogClient catalog;
~~~

Khi không tìm thấy bean phù hợp, context fail sớm. Cách này đặc biệt có giá trị khi **migration từ `@MockBean` cũ** và bạn cần chứng minh đang thay đúng bean trong context, không vô tình đăng ký mới.

| Chế độ | Hành vi khi bean đích tồn tại | Khi bean không tồn tại |
| --- | --- | --- |
| `@MockitoBean` mặc định | Replace bean bằng mock | Có thể tạo bean mock mới |
| `@MockitoBean(enforceOverride = true)` | Replace bean bằng mock | **Fail** |
| `@MockitoSpyBean` | Wrap bean hiện hữu bằng spy | **Fail**, vì không có bean để wrap |

Không thêm `enforceOverride=true` một cách máy móc cho mọi `@WebMvcTest`: slice có thể cố ý không nạp collaborator thật và cần tạo mock mới. Hãy phân biệt “bean bắt buộc tồn tại để thay” với “collaborator chỉ được đưa vào context test”.

## 9. Ví dụ Java 17 chạy được với Spring TestContext

Ta xây một dịch vụ tạo báo giá có hai thành phần:

- `CatalogClient`: cổng lấy đơn giá, đại diện một phụ thuộc ngoài.
- `QuoteService`: SUT thật, tính tổng và validate đầu vào.

Spring sẽ quản lý `QuoteService` và `CatalogClient`; test thay `CatalogClient` bằng `@MockitoBean`.

### 9.1. Mã production và cấu hình context

Lưu vào `src/main/java/com/example/pricing/QuoteService.java`:

~~~java
package com.example.pricing;

import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

public final class QuoteService {
    private final CatalogClient catalog;

    public QuoteService(CatalogClient catalog) {
        this.catalog = Objects.requireNonNull(catalog);
    }

    public Quote create(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        BigDecimal price = Objects.requireNonNull(
                catalog.priceFor(sku), "Catalog price missing");

        return new Quote(
                sku, quantity,
                price.multiply(BigDecimal.valueOf(quantity)));
    }
}

record Quote(String sku, int quantity, BigDecimal total) {}

interface CatalogClient {
    BigDecimal priceFor(String sku);
}

@Configuration(proxyBeanMethods = false)
class QuoteModule {
    @Bean
    CatalogClient catalogClient() {
        // Guard: nếu override chưa hoạt động, test phải thấy lỗi.
        return sku -> {
            throw new IllegalStateException(
                    "Real catalog adapter must not be called in this test");
        };
    }

    @Bean
    QuoteService quoteService(CatalogClient catalogClient) {
        return new QuoteService(catalogClient);
    }
}
~~~

`QuoteModule` có hai bean. `CatalogClient` minh họa một adapter có thể kết nối ra ngoài trong ứng dụng thật; ở ví dụ này, implementation gốc chỉ ném lỗi có chủ đích để tránh bất kỳ I/O thật nào.

Không đưa `QuoteService` thành mock. Ta muốn kiểm tra validation và phép nhân **của SUT**.

### 9.2. Test Spring Framework không cần Spring Boot

Lưu vào `src/test/java/com/example/pricing/QuoteSpringTest.java`:

~~~java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(QuoteModule.class)
class QuoteSpringTest {
    @Autowired
    QuoteService quotes;

    @MockitoBean(enforceOverride = true)
    CatalogClient catalog;

    @Test
    void replacesCatalogBeanUsedByService() {
        when(catalog.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        Quote actual = quotes.create("BOOK-1", 2);

        assertEquals(
                new Quote("BOOK-1", 2, new BigDecimal("100.00")),
                actual);

        verify(catalog).priceFor("BOOK-1");
    }

    @Test
    void rejectsInputBeforeReadingCatalog() {
        assertThrows(
                IllegalArgumentException.class,
                () -> quotes.create("", 2));

        verifyNoInteractions(catalog);
    }
}
~~~

**Tại sao test này chứng minh annotation được tích hợp đúng?**

1. Spring khởi tạo `ApplicationContext` bằng `QuoteModule`.
2. TestContext dùng `@MockitoBean(enforceOverride = true)` để **thay** bean `CatalogClient` vốn đã khai báo.
3. Spring inject mock vào `QuoteService` khi tạo bean.
4. Test stub `catalog.priceFor("BOOK-1")`, gọi **SUT thật** và assert tổng.
5. `verify(catalog)` xác nhận dịch vụ đã sử dụng mock mà test sở hữu.

Không có truy cập HTTP, database hoặc file trong kịch bản này.

### 9.3. Thay @SpringJUnitConfig bằng @SpringBootTest khi cần Spring Boot

Nếu ứng dụng cần kiểm tra Boot auto-configuration, properties hoặc wiring dưới Spring Boot, có thể viết lớp test tương tự với:

~~~java
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(classes = QuoteModule.class)
class QuoteBootTest {
    @Autowired
    QuoteService quotes;

    @MockitoBean(enforceOverride = true)
    CatalogClient catalog;

    // Các @Test tương tự QuoteSpringTest.
}
~~~

Đây là **mẫu khác** với `@SpringJUnitConfig`, không cần thêm cả hai annotation lên cùng một class. Với `@SpringBootTest`, Boot dùng Spring TestContext để nạp context theo Spring Boot; còn `@MockitoBean` vẫn do Spring Framework cung cấp.

`@SpringBootTest` có thể tốn thời gian hơn một test Mockito thuần. Nếu bạn chỉ muốn kiểm tra số học và quyết định gọi catalog, một test với constructor injection và `MockitoExtension` là đủ.

## 10. Cấu hình Gradle cho nhánh Spring Boot có annotation mới

Ví dụ `build.gradle` dành cho nhánh **Spring Boot 3.5.x / Framework 6.2.x**, sử dụng Java 17:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Đây là **cấu hình ví dụ cố định theo một nhánh**, không phải hướng dẫn chọn bản mới nhất hay yêu cầu mọi dự án dùng đúng version trên. Trong dự án thực, dùng Spring Boot BOM/dependency management tương thích, tránh ghim riêng phiên bản `spring-test` hoặc Mockito khác với các thư viện còn lại.

Chạy:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.pricing.QuoteSpringTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.pricing.QuoteSpringTest'
~~~

**Khi nâng lên Spring Boot 4.x:** đổi version plugin/BOM theo đúng nhánh đã chọn và rà soát migration guide cho **toàn bộ dependency/test infrastructure**, không chỉ đổi một dòng version. Spring Boot 4 dùng Spring Framework 7.x; `spring-boot-starter-test` vẫn là starter chính cho test thông dụng, nhưng có thêm những mô-đun test theo feature cần được xem xét tùy ứng dụng.

## 11. Đối chiếu với unit test Mockito thuần

Nếu `QuoteService` chỉ cần constructor injection, test không nhất thiết phải khởi tạo Spring:

~~~java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteUnitTest {
    @Mock
    CatalogClient catalog;

    @Test
    void calculatesTotalWithoutSpringContext() {
        QuoteService quotes = new QuoteService(catalog);

        when(catalog.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        assertEquals(
                new Quote("BOOK-1", 2, new BigDecimal("100.00")),
                quotes.create("BOOK-1", 2));

        verify(catalog).priceFor("BOOK-1");
    }
}
~~~

Cả `QuoteUnitTest` và `QuoteSpringTest` đều kiểm tra phép nhân trong SUT. Nhưng chỉ `QuoteSpringTest` còn kiểm tra rằng **Spring Context thực sự inject bean được override**.

### 11.1. Bảng chọn test theo mục tiêu

| Mục tiêu | Lựa chọn hợp lý |
| --- | --- |
| Kiểm tra phép tính, retry, branch logic của một service | MockitoExtension + `@Mock` |
| Kiểm tra Spring DI/wiring và bean override trong một context nhỏ | `@SpringJUnitConfig` + `@MockitoBean` |
| Kiểm tra Boot auto-configuration hoặc behavior liên quan Boot | `@SpringBootTest` |
| Kiểm tra controller slice mà không nạp toàn bộ ứng dụng | Slice test như `@WebMvcTest` + `@MockitoBean` |
| Kiểm tra repository/transaction với DB thật | Integration test có DB test riêng |
| Kiểm tra một adapter HTTP thật xử lý request/response đúng | Contract/integration test với server giả lập |
| Chỉ cần object trả giá trị trong bộ nhớ | Stub hoặc fake, có thể không cần Spring |

Không có lý do chuyển toàn bộ unit test hiện tại từ `@Mock` thành `@MockitoBean` chỉ vì Spring Boot nâng cấp.

## 12. Trường hợp @Configuration: không thể thay trực tiếp annotation

Một số dự án Boot 3.x đặt mock trong lớp `@TestConfiguration`:

~~~java
// Kiểu cũ - không dùng làm đích migration trực tiếp.
@TestConfiguration
class SharedMockConfig {
    @MockBean
    CatalogClient catalog;
}
~~~

Với `@MockitoBean` và `@MockitoSpyBean` của Spring TestContext, **không chuyển field annotation này sang `@Configuration` hoặc `@TestConfiguration`**. Cơ sở hạ tầng override tìm annotation trên **test class**, field trong test class hoặc các vị trí TestContext hỗ trợ theo phiên bản; annotation trên field của configuration class không tương đương.

Cách đơn giản nhất:

~~~java
@SpringBootTest
class QuoteBootTest {
    @MockitoBean
    CatalogClient catalog;
}
~~~

Nếu nhiều test cần một tập mock tương tự, và Spring Framework tương ứng **hỗ trợ khai báo type-level** (ví dụ Framework 6.2.2+):

~~~java
@MockitoBean(types = {CatalogClient.class})
@SpringBootTest
class QuoteBootTest {
    // Không cần khai báo field khi test không stub/verify trực tiếp.
}
~~~

Để tái dùng cấu hình test, tạo một **composed annotation** trên test class:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@MockitoBean(types = CatalogClient.class)
public @interface WithMockCatalog {
}
~~~

~~~java
@WithMockCatalog
@SpringBootTest
class QuoteBootTest {
    // ...
}
~~~

Nếu dùng composed annotation này, phải đặt nó trong **file Java riêng có tên khớp với public annotation** trong dự án thực. Đây là mẫu thiết kế, không phải một file thứ ba bắt buộc để chạy hai test ở mục 9.

Đặc biệt: **type-level declarations không có sẵn trong Framework 6.2.0 đầu tiên**. Với phiên bản đó, dùng field-level hoặc nâng lên bản patch thích hợp theo BOM.

## 13. Bean có nhiều implementation: name, @Qualifier và cache

Giả sử context có hai bean cùng kiểu:

~~~java
@Bean("primaryCatalog")
CatalogClient primaryCatalog() {
    return sku -> new BigDecimal("50.00");
}

@Bean("backupCatalog")
CatalogClient backupCatalog() {
    return sku -> new BigDecimal("55.00");
}
~~~

Nếu viết:

~~~java
@MockitoBean
CatalogClient catalog;
~~~

framework không nhất thiết xác định được bean nào cần thay. Có thể dùng `@Qualifier` hoặc tên rõ ràng:

~~~java
@MockitoBean
@Qualifier("primaryCatalog")
CatalogClient catalog;
~~~

hoặc:

~~~java
@MockitoBean(name = "primaryCatalog")
CatalogClient catalog;
~~~

Khi type không duy nhất, bean name và qualifier thuộc **hợp đồng cấu hình test**. Nếu sau migration context báo ambiguity hoặc chọn nhầm bean, kiểm tra qualifier thay vì mở matcher quá rộng hoặc mock cả hai bean vô điều kiện.

### 13.1. Tên field có thể ảnh hưởng ApplicationContext cache

Spring TestContext dùng metadata bean override khi quyết định tái sử dụng `ApplicationContext`. Tên field có thể đóng vai trò **fallback qualifier**.

Hai test:

~~~java
@MockitoBean CatalogClient catalog;
~~~

và:

~~~java
@MockitoBean CatalogClient priceGateway;
~~~

có thể được xem là hai cấu hình override khác nhau, dẫn tới thêm context được tạo thay vì reuse. Khi nhiều test cùng mock **một bean**, nên dùng field name nhất quán hoặc qualifier/name tường minh.

Đây là vấn đề về **thời gian chạy test** và tái sử dụng context, không phải lý do ép tất cả test dùng một singleton mock toàn cục.

## 14. Spy cần bean thật: khác biệt với @SpyBean cũ

`@MockitoSpyBean` dùng chiến lược **WRAP** và yêu cầu chính xác một bean phù hợp đã tồn tại. Trong một số cách dùng cũ, `@SpyBean` của Boot có thể tạo thêm một đối tượng khi không tìm thấy bean phù hợp; code mới không nên dựa vào điều đó.

Ví dụ:

~~~java
@MockitoSpyBean
PriceFormatter formatter;
~~~

trước hết phải có bean `PriceFormatter` trong context.

Một số tình huống migration thường gây lỗi:

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không thấy bean để spy | Bean không được scan/import trong slice | Chọn lại slice hoặc import configuration đúng |
| Có hai bean cùng type | Không chọn được chính xác một candidate | Thêm qualifier hoặc bean name |
| Spy tự chạy method thật | Method chưa stub hoặc dùng `when(spy.method())` | Dùng `doReturn` nếu cần tránh code thật ở setup |
| Spy ở bean AOP khiến verify khó hiểu | Test đang thấy proxy thay vì target spy | Kiểm tra hướng dẫn `AopTestUtils`/Mockito theo phiên bản |
| Spy đến HTTP/DB không mong muốn | Method thật có I/O | Mock một interface ở ranh giới thay vì spy adapter thật |

### 14.1. Khi nào nên bỏ spy để dùng mock?

Nếu mục tiêu chỉ là “dịch vụ phải nhận một đơn giá xác định”, dùng `@MockitoBean` để thay catalog bean bằng mock. Spy trên adapter giá thật có thể kích hoạt HTTP request từ method chưa stub.

Spy hợp lý hơn với một bean **có hành vi thật cần bảo tồn**, ví dụ formatter thuần, policy hoặc logic legacy. Nó vẫn là partial mock nên cần kiểm soát tác dụng phụ.

## 15. Spring AOP proxy và các thay đổi cần kiểm tra

Spring có thể bọc bean bởi proxy vì `@Transactional`, `@Cacheable` hoặc lời khuyên AOP khác. Bean override có thể thay đổi cấu trúc proxy:

- `@MockitoBean` thay bean bằng **bare mock**. Bean mock không tự giữ các AOP advice vốn áp dụng lên bean bị thay.
- `@MockitoSpyBean` tạo spy từ bean gốc; AOP proxy (nếu có) có thể tiếp tục bao bên ngoài spy. Test có thể nhìn thấy proxy, không trực tiếp cầm target spy.

Điều này ảnh hưởng verify/stubbing, đặc biệt khi test dùng `@SpyBean(proxyTargetAware = true)` trong Boot cũ. **Không mặc định rằng thuộc tính cũ được giữ nguyên tên hoặc cùng ý nghĩa** ở annotation mới.

Nếu test nhận proxy:

1. Xác định thực sự cần verify **lời gọi trên spy** hay kết quả quan sát qua public API.
2. Xem tài liệu Spring AOP cho cách lấy target đúng, ví dụ `AopTestUtils.getUltimateTargetObject(...)` khi phù hợp.
3. Tránh lấy target và verify quá sâu nếu chỉ cần assert kết quả nghiệp vụ.
4. Xác minh test Spring transaction/cache ở mức phù hợp, không suy luận việc mock bean chứng minh AOP thật chạy.

Nguồn: [Spring TestContext — Bean Overriding in Tests và AOP proxies](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html).

## 16. Scope, FactoryBean, ContextHierarchy và giới hạn khác

Một đợt thay annotation có thể làm lộ những giả định ngầm của test.

### 16.1. Scope bean

Trong Framework 6.2.0, Javadoc của `@MockitoBean` và `@MockitoSpyBean` ghi hạn chế liên quan singleton bean. Ở tài liệu Framework 7.1, cơ chế override còn được mô tả cách **chuyển một bean không-singleton thành singleton** trong một số tình huống.

Vì vậy **đừng suy ra tương thích một-một cho request/prototype/session-scoped bean** giữa mọi phiên bản. Hãy kiểm tra Javadoc đúng phiên bản và cân nhắc test riêng cho scope.

### 16.2. FactoryBean

Nếu bean do `FactoryBean` tạo, override bằng mock có thể thay **sản phẩm được tạo**, chứ không đơn thuần thay một trường factory trong test. Với spy, cơ chế wrap cũng nhắm tới object được tạo, không nhất thiết chính `FactoryBean`.

Nếu test cũ tác động vào factory, cần kiểm tra lại bean identity sau migration.

### 16.3. ContextHierarchy

Với `@ContextHierarchy`, override có thể áp dụng lên nhiều context level theo mặc định. Ở Framework **6.2.6+**, thuộc tính `contextName` giúp nhắm tới một mức cụ thể:

~~~java
@MockitoBean(contextName = "application")
CatalogClient catalog;
~~~

Tên này phải tương ứng tên cấu hình trong `@ContextConfiguration(name = "application")`. Không dùng `contextName` khi đang chạy Framework 6.2.0–6.2.5, vì Javadoc ở những bản đầu chưa có thuộc tính đó.

### 16.4. @TestBean không phải Mockito mock

Spring Framework cũng có `@TestBean` để override bằng implementation test mà không dùng Mockito. Chọn nó khi một fake hoặc implementation test thật rõ ràng hơn:

~~~java
@TestBean
CatalogClient catalog;
~~~

Nhưng `@TestBean` có quy tắc tìm factory method riêng; không coi nó là cú pháp thay thế trực tiếp cho `@MockitoBean`. Đây là một hướng thiết kế khác, phù hợp khi test cần một fake in-memory thay vì verify tương tác.

## 17. Reset giữa các test và Spring Context caching

Một điểm rất dễ nhầm:

- Test Mockito thuần thường tạo **mock mới cho từng phương thức test** bằng `MockitoExtension`.
- Spring TestContext có thể **cache và tái sử dụng ApplicationContext** giữa các test có cấu hình tương đương.
- Mock bean nằm trong context có lifecycle được Spring TestContext quản lý; `@MockitoBean` có thuộc tính `reset`, mặc định thường là **AFTER** để reset mock sau mỗi test method.

Ví dụ tường minh:

~~~java
import org.springframework.test.context.bean.override.mockito.MockReset;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean(reset = MockReset.AFTER)
CatalogClient catalog;
~~~

Không nhầm import `MockReset` của Boot cũ:

~~~java
// Cũ (Boot 3.x, deprecated):
org.springframework.boot.test.mock.mockito.MockReset

// Mới (Framework 6.2+):
org.springframework.test.context.bean.override.mockito.MockReset
~~~

### 17.1. Reset có nghĩa gì trong ngữ cảnh này?

Việc **framework chủ động reset mock bean giữa các test** giúp ngăn stubbing và invocation từ kịch bản trước ảnh hưởng kịch bản sau khi context được reuse.

Điều đó khác với anti-pattern **tự gọi `Mockito.reset(mock)` trong test** chỉ để che một fixture dùng chung sai phạm vi. Nếu dự án cần các chế độ `BEFORE`, `AFTER` hoặc `NONE`, hãy hiểu chính sách TestContext, thứ tự lifecycle và yêu cầu test isolation trước khi thay.

Reset **không** tự xóa:

- Dữ liệu trong database test, cache của SUT, file hoặc queue.
- State trong fake do test tự tạo.
- Một singleton/static state không thuộc Mockito.
- Tác dụng phụ của spy đã thực hiện thật.

### 17.2. Chạy song song và shared ApplicationContext

Khi nhiều test class cùng dùng một context cache và mock bean, khả năng concurrent mutation/stubbing là một rủi ro cần đánh giá. Đừng giả định reset AFTER khiến mọi test song song cùng context trở nên an toàn.

Với kịch bản cần song song, hãy thiết kế phân tách context/fixture hoặc kiểm soát việc chạy và tài nguyên chia sẻ. Tránh sử dụng mutable shared state làm điều kiện tiên quyết của test.

## 18. Migration theo từng giai đoạn, không thay hàng loạt mù quáng

### Giai đoạn A — Khảo sát trước khi sửa code

Ghi nhận:

1. Spring Boot version thực tế từ BOM/plugin của **dự án**, không từ suy đoán.
2. Spring Framework version do Boot quản lý.
3. Các vị trí dùng `@MockBean`, `@SpyBean`, `@MockBeans`, `@SpyBeans`, `MockReset`.
4. Annotation xuất hiện trên field test, type-level hay trong `@Configuration`.
5. Các bean có nhiều candidate, qualifier hoặc name cố định.
6. Các test dùng AOP proxy, scoped bean, `FactoryBean`, context hierarchy.
7. Các test thật sự cần Spring Context hay có thể chuyển thành Mockito unit test.

### Giai đoạn B — Nâng tới nhánh có Framework 6.2

Nếu đang ở **Boot 3.3**: không thay import sang `@MockitoBean` trước khi nâng Spring Framework qua một nhánh Boot tương thích (thường Boot 3.4/3.5).

Nếu đã ở **Boot 3.4/3.5**: có thể migrate dần từng test. Annotation cũ vẫn có trong nhánh nhưng deprecated, giúp so sánh song song khi cần.

### Giai đoạn C — Chuyển trường hợp đơn giản trước

Tìm field:

~~~java
@MockBean
CatalogClient catalog;
~~~

đổi thành:

~~~java
@MockitoBean
CatalogClient catalog;
~~~

Với spy:

~~~java
@SpyBean PriceFormatter formatter;
~~~

đổi thành:

~~~java
@MockitoSpyBean PriceFormatter formatter;
~~~

Đừng quên đổi **import**. Kiểm tra test có thực sự dùng đúng bean sau override.

### Giai đoạn D — Xử lý trường hợp đặc biệt

Theo thứ tự ưu tiên:

1. `@Configuration` chứa annotation cũ: chuyển sang field của test hoặc type-level/composed annotation theo phiên bản.
2. Bean không có trong context: quyết định nên tạo mới hay cần `enforceOverride=true`.
3. Nhiều bean cùng kiểu: bổ sung `name`/`@Qualifier`.
4. Spy: bảo đảm một bean thật tồn tại; đánh giá code thật và AOP.
5. Context hierarchy, scope, FactoryBean: đối chiếu docs phù hợp.
6. Context cache và reset: bảo đảm test độc lập, không chia sẻ stubbing lẫn nhau.

### Giai đoạn E — Chạy các tầng kiểm thử đúng mục tiêu

Đối với mỗi nhóm đã migrate:

- Biên dịch test để phát hiện import/attribute không còn tồn tại.
- Chạy một test riêng để kiểm tra wiring và stubbing.
- Chạy cả test class để kiểm tra context reuse/reset.
- Chạy cả module để tìm cache/context mismatch.
- Chạy CI trong cấu hình song song thực tế nếu có.
- Tách riêng integration/contract test cho HTTP, DB, broker.

### Giai đoạn F — Sau đó mới nâng Spring Boot 4

Spring Boot 4 đã bỏ annotation Boot cũ. Nếu còn `@MockBean`/`@SpyBean`, cần chuyển trước hoặc trong nâng cấp. Ngoài annotation, Boot 4 có những thay đổi khác về cấu trúc starter, hệ Jakarta, Java/testing stack; hãy theo [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide).

**Không nâng major chỉ bằng thay hai import.** Có thể một test Mockito đã sửa đúng nhưng module vẫn fail vì những thay đổi dependency hoặc auto-configuration khác.

## 19. Những lỗi thường gặp sau migration

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| `Cannot resolve symbol MockitoBean` | Framework chưa đạt 6.2 hoặc spring-test không phù hợp | Kiểm tra nhánh Boot/Framework và dependency management |
| `Cannot resolve symbol MockBean` trên Boot 4 | API Boot cũ đã bị loại bỏ | Chuyển sang annotation Framework |
| Test có `@Mock` nhưng SUT bean không nhận mock | `@Mock` không override Spring Context | Dùng `@MockitoBean` nếu cần Spring wiring |
| Bean không có mà test vẫn nạp context | `@MockitoBean` mặc định có thể create | Xem `enforceOverride=true` nếu phải thay bean có sẵn |
| `No bean to spy` | `@MockitoSpyBean` cần bean hiện hữu | Cấu hình context/slice và qualifier |
| `NoUniqueBeanDefinitionException` | Có nhiều bean cùng type | Chọn đúng name hoặc `@Qualifier` |
| Migrate field trong `@TestConfiguration` nhưng không có tác dụng | Vị trí annotation mới không được hỗ trợ | Chuyển lên test class/type-level theo phiên bản |
| Type-level `types` không biên dịch trên bản 6.2 đầu | Chưa có thuộc tính trong Javadoc 6.2.0 | Dùng field-level hoặc nâng bản vá Spring được BOM quản lý |
| `contextName` không biên dịch | Framework thấp hơn 6.2.6 | Kiểm tra Javadoc nhánh hoặc bỏ thuộc tính |
| Test spy gọi HTTP/DB thật | Spy giữ method thật khi chưa stub | Mock ranh giới, dùng `doReturn` nếu thật sự cần spy |
| Verify spy AOP không thấy invocation | Đang verify proxy khác target | Kiểm tra AOP target và hợp đồng test |
| Test suite chậm hơn sau migration | Context cache bị phân mảnh do field name/qualifier | Chuẩn hóa tên field và metadata override |
| Test khác nhận stub cũ hoặc reset giữa chừng | Context/mock dùng chung, lifecycle hoặc parallel | Kiểm tra `MockReset` và việc chia sẻ context |
| Một số slice test fail | Bean đích không nằm trong slice | Bổ sung mock/fake theo phạm vi slice, không mở cả app mặc định |
| Test Spring Context đã pass nhưng behavior thật vẫn lỗi | Mock che implementation adapter | Bổ sung integration/contract test cho adapter |

### 19.1. Đọc lỗi từ điểm gốc

Nếu test fail khi nạp context, lỗi thường nằm ở **bean resolution hoặc override lifecycle**, chưa phải ở dòng `assertEquals`. Hãy tìm nguyên nhân gốc trong stack trace:

- Không tìm được bean để wrap.
- Có nhiều bean cùng kiểu.
- Annotation không được xử lý vì đặt sai vị trí.
- Bean scope/proxy không phù hợp.

Nếu context đã nạp nhưng kết quả sai, kiểm tra:

- SUT có đang dùng đúng mock?
- Stub có khớp argument matcher?
- Có thêm invocation vào mock không?
- Spy có đang gọi code thật?
- Việc reset giữa test có làm mất stub lúc đang dùng không?

## 20. Viết test tương tác vừa đủ sau khi đổi annotation

Migration không phải cơ hội “khóa” mọi lời gọi nội bộ:

~~~java
when(catalog.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));

Quote actual = quotes.create("BOOK-1", 2);

assertEquals(
        new Quote("BOOK-1", 2, new BigDecimal("100.00")),
        actual);

verify(catalog).priceFor("BOOK-1");
~~~

Trong test này, `assertEquals` bảo vệ kết quả, `verify` bảo vệ tương tác catalog cần thiết nếu có ý nghĩa. Nếu SUT thêm cache hoặc thay cách lấy giá nhưng vẫn đảm bảo hợp đồng, một verification quá cụ thể về số lần có thể khiến test dễ vỡ.

Tương tự, không thêm `verifyNoMoreInteractions` vào mọi test chỉ để “đảm bảo mock sạch”, và không dùng `Mockito.reset` giữa các giai đoạn của một test nghiệp vụ. Giữ sự khác biệt:

- **Stubbing:** tạo phản hồi để đưa SUT qua nhánh mong muốn.
- **Assertion:** kiểm tra kết quả/ngoại lệ công khai.
- **Verification:** kiểm tra tương tác bắt buộc hoặc hành vi bị cấm.
- **Bean override annotation:** bảo đảm Spring wiring dùng đúng test double.
- **Integration test:** chứng minh adapter và cơ sở hạ tầng thật.

## 21. Bài tập thực hành

### Bài 1 — Phân loại theo phiên bản

Dự án A dùng Boot 3.3, dự án B dùng Boot 3.5, dự án C dùng Boot 4.0. Với từng dự án, cho biết `@MockBean`/`@MockitoBean` có sẵn hay không và lý do một lệnh import có thể fail.

### Bài 2 — Chuyển field-level

Cho một `@SpringBootTest` dùng `@MockBean CatalogClient catalog`. Đổi đúng import/annotation sang `@MockitoBean`, giữ nguyên `when`, `assertEquals` và `verify`.

### Bài 3 — Không nhầm @Mock với @MockitoBean

Viết test đầu tiên bằng `MockitoExtension`, tạo `QuoteService` bằng constructor. Sau đó viết test thứ hai bằng `SpringJUnitConfig`, lấy `QuoteService` từ Spring Context và dùng `@MockitoBean` để thay `CatalogClient`. So sánh mục tiêu hai test.

### Bài 4 — enforceOverride và bean thiếu

Cố tình bỏ bean `CatalogClient` khỏi configuration, rồi thử `@MockitoBean` và `@MockitoBean(enforceOverride=true)`. Dự đoán bean mới được tạo hay context thất bại. Sửa lỗi bằng cấu hình bean đúng thay vì che wiring sai.

### Bài 5 — Spy phải có target

Tạo bean formatter thuần và test bằng `@MockitoSpyBean`. Sau đó bỏ bean formatter khỏi context; quan sát lý do không thể spy một bean không tồn tại.

### Bài 6 — Nhiều candidate

Tạo hai bean `CatalogClient` tên `primaryCatalog` và `backupCatalog`. Dùng `@Qualifier("primaryCatalog")` hoặc `@MockitoBean(name="primaryCatalog")` để nhắm đúng bean.

### Bài 7 — Annotation trong @TestConfiguration

Đưa `@MockBean` cũ vào `@TestConfiguration`, sau đó thử chỉ đổi tên thành `@MockitoBean` trong cùng class. Giải thích vì sao cần chuyển lên test field/type-level, và chọn giải pháp phù hợp cho Framework 6.2.0 so với 6.2.2+.

### Bài 8 — Mốc patch-level

So sánh Javadoc Framework 6.2.0 và 6.2.19. Tìm thời điểm có `types`, `contextName`, và giải thích vì sao code dùng type-level annotation có thể biên dịch ở một dự án mà thất bại ở dự án khác.

### Bài 9 — Chọn tầng test

Với các yêu cầu “tính tổng giá”, “đảm bảo Spring inject đúng catalog override”, “kiểm tra mapping controller”, “kiểm tra adapter HTTP”, chọn Mockito unit test, Spring TestContext, Spring Boot slice hoặc integration test và giải thích.

### Bài 10 — Reset và context cache

Viết hai test dùng một bean mock có context được cache. Giải thích vai trò `MockReset.AFTER` và vì sao không nên song song stub cùng một mock chia sẻ trong context mà không có chiến lược isolation.

### Bài 11 — Spring AOP

Giả sử bean formatter bị AOP proxy bọc. Phân tích khác biệt khi thay bean bằng `@MockitoBean` và khi bao bằng `@MockitoSpyBean`. Chỉ ra tại sao verification có thể cần hiểu proxy/target.

### Bài 12 — Checklist migration nhóm

Lập checklist cho một repository Boot 3.5 định nâng Boot 4: tìm annotation cũ, chuyển field-level, kiểm tra `@Configuration`, qualifier, spy, scope, context cache, chạy test một lớp/whole suite và kiểm tra các thay đổi khác của Boot 4.

## 22. Checklist kết thúc bài

- [ ] Phân biệt Mockito `@Mock` với Spring TestContext `@MockitoBean`.
- [ ] Biết các annotation cũ của Boot là `@MockBean` và `@SpyBean`.
- [ ] Nhớ Boot 3.4 deprecated hai annotation cũ, Boot 4.0 đã loại bỏ.
- [ ] Biết Framework 6.2 giới thiệu `@MockitoBean`/`@MockitoSpyBean`.
- [ ] Nhớ package mới nằm dưới `org.springframework.test.context.bean.override.mockito`.
- [ ] Đối chiếu Boot 3.3/3.4/3.5/4.x với Framework 6.1/6.2/7.x.
- [ ] Không ép nâng riêng spring-test không đồng bộ với Boot BOM.
- [ ] Biết field-level annotation là mẫu tương thích với Framework 6.2.0.
- [ ] Biết type-level `types` và `contextName` có ngưỡng patch-level riêng.
- [ ] Biết `@MockitoBean` mặc định replace hoặc create; `enforceOverride` yêu cầu bean tồn tại.
- [ ] Biết `@MockitoSpyBean` cần target bean có sẵn và có thể chạy code thật.
- [ ] Không đặt field `@MockitoBean` trong `@Configuration` như cách cũ.
- [ ] Biết chọn bean bằng `name` hoặc `@Qualifier` khi có nhiều candidate.
- [ ] Hiểu field name/qualifier có thể ảnh hưởng Spring Context cache.
- [ ] Hiểu AOP proxy và bean scope có thể khiến migration không tương đương hoàn toàn.
- [ ] Phân biệt reset mock bean trong Spring context với việc tự reset Mockito mock để che lỗi.
- [ ] Không ngộ nhận `@MockitoBean` là một integration test của adapter thật.
- [ ] Biết dùng `MockitoExtension` khi chỉ cần unit test nhanh.
- [ ] Giữ SUT thật, stub tối thiểu, assert output và verify tương tác vừa đủ.
- [ ] Có kế hoạch chuyển đổi trước khi nâng Spring Boot major và chạy CI đầy đủ.

**Ghi nhớ:** thay đổi annotation Mockito trong Spring là sự chuyển dịch trách nhiệm **bean override từ Spring Boot sang Spring Framework TestContext**. Hãy căn cứ vào phiên bản chính xác, chọn đúng annotation cho đúng tầng test, xác nhận bean nào đang bị thay hoặc bao, rồi di chuyển từng nhóm test với kiểm chứng. Đừng chỉ thay import; hãy bảo vệ vòng đời, cấu hình Spring và hợp đồng nghiệp vụ để bộ test vẫn đáng tin khi nâng cấp.

