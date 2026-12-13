# Proxy, AOP và việc quan sát bean gốc hoặc bean được bọc

> **Kết hợp Spring — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Trong unit test Java, Mockito có thể tạo mock, stub phản hồi bằng `when(...).thenReturn(...)`, kiểm tra tương tác với `verify(...)` và đọc dữ liệu bằng `ArgumentCaptor`. Nhưng khi ứng dụng dùng **Spring AOP**, đối tượng được inject dưới tên một bean đôi khi **không phải instance của lớp nghiệp vụ gốc**. Spring có thể đưa vào một **proxy** đứng trước *target object* để thực hiện transaction, security, cache, retry hoặc advice do ứng dụng định nghĩa. Bài học này giúp phân biệt **bean đang được inject**, **Spring AOP proxy**, **target thật**, **Mockito mock/spy**, từ đó chọn đúng nơi đặt stubbing và verification; tránh những test pass ở tầng unit nhưng bỏ qua hành vi AOP, hoặc những test giòn vì cố quan sát chi tiết nội bộ của proxy.

## 1. Một biến tên `service` có thể trỏ đến đối tượng nào?

Giả sử code ứng dụng:

```java
public interface CheckoutService {
    Receipt checkout(String orderId);
}

@Service
class DefaultCheckoutService implements CheckoutService {
    @Override
    @Transactional
    public Receipt checkout(String orderId) {
        // Đọc dữ liệu, ghi trạng thái, tạo Receipt...
        return null; // Chỉ minh họa cấu trúc.
    }
}
```

Với cấu hình proxy-based transaction management phù hợp, lời gọi từ một bean khác tới `CheckoutService` có thể đi qua Spring AOP proxy. Một biến được inject:

```java
@Autowired
CheckoutService service;
```

có thể nhận **proxy** thay vì trực tiếp nhận `DefaultCheckoutService`. Proxy được tạo để các lời gọi đủ điều kiện đi qua interceptor trước khi chuyển tới target thực.

```mermaid
flowchart LR
    C[Controller hoặc test Spring] -->|checkout| P[Spring AOP proxy]
    P --> A[Interceptor / advice]
    A --> T[DefaultCheckoutService target]
    T --> R[Repository hoặc gateway]
    R --> T
    T --> A
    A --> P
    P --> C
```

Có hai khái niệm khác nhau:

- **Target:** object thực thi logic nghiệp vụ của `DefaultCheckoutService`.
- **Proxy:** object mà caller thường nhận từ Spring và gọi vào; nó áp dụng advice phù hợp rồi ủy quyền tới target.

**Mockito mock/spy là một khái niệm khác.** Một Spring AOP proxy thông thường **không tự trở thành Mockito mock** chỉ vì Spring sinh ra proxy. Ngược lại, một Mockito mock thay thế dependency có thể được đặt trong ApplicationContext để bean khác sử dụng.

### Vì sao sự phân biệt này ảnh hưởng test?

Nếu bạn viết:

```java
verify(service).checkout("ORD-17");
```

mà `service` là **Spring AOP proxy thông thường**, không phải Mockito mock/spy, Mockito có thể báo `NotAMockException`. Mockito `verify` chỉ hoạt động trên đối tượng thực sự được Mockito quản lý.

Nếu bạn thay **toàn bộ `CheckoutService` bằng Mockito mock**, `verify(service).checkout(...)` có thể chạy, nhưng **logic `DefaultCheckoutService.checkout(...)` không hề được kiểm thử**. Nếu mục tiêu là xác minh transaction hoặc advice, việc mock chính SUT còn làm mất đối tượng cần quan sát.

## 2. JDK dynamic proxy và class-based proxy

Spring AOP thường tạo proxy theo hai cơ chế chính:

| Kiểu proxy | Đặc điểm | Rủi ro kiểm thử |
| --- | --- | --- |
| **JDK dynamic proxy** | Proxy triển khai một hoặc nhiều interface của bean; caller thường inject theo interface. | Không nên cast tùy tiện proxy về lớp target cụ thể. |
| **Class-based proxy (CGLIB)** | Proxy là lớp con được tạo dựa trên target class, trong những trường hợp framework hỗ trợ. | Phương thức `final` không thể được override để advice; các phương thức `private` cũng không thể được advice bằng cơ chế override. |

Việc Spring chọn loại proxy phụ thuộc **interface của bean**, cấu hình AOP, các cấu hình proxy chung của ứng dụng và phiên bản framework. Không nên kết luận “có interface thì chắc chắn JDK proxy” nếu môi trường đã bật class-based proxy.

Kiểm tra lúc chạy bằng Spring:

```java
import org.springframework.aop.support.AopUtils;

boolean proxied = AopUtils.isAopProxy(service);
boolean jdk = AopUtils.isJdkDynamicProxy(service);
boolean classBased = AopUtils.isCglibProxy(service);
Class<?> targetType = AopUtils.getTargetClass(service);
```

`AopUtils.getTargetClass(...)` hỗ trợ tìm **kiểu target**, không có nghĩa trả về instance target. Nếu test chỉ cần bảo đảm lời gọi qua advice, hãy gọi bean từ ApplicationContext và kiểm tra hiệu ứng của advice; việc lấy lớp target chỉ là bước chẩn đoán.

### Cast dựa vào lớp cụ thể dễ gây lỗi

```java
CheckoutService service = context.getBean(CheckoutService.class);

// Có thể lỗi nếu service là JDK dynamic proxy:
// DefaultCheckoutService impl = (DefaultCheckoutService) service;
```

Với JDK dynamic proxy, đối tượng có thể implement `CheckoutService` mà **không kế thừa `DefaultCheckoutService`**. Trong test và code sản phẩm, nên inject theo interface nếu đó là hợp đồng của bean.

### Proxy class-based không giải quyết mọi thứ

CGLIB có thể giúp proxy hóa những bean không có interface thích hợp, nhưng nó không biến mọi method thành advised method. Các ràng buộc về `private`, `final`, khả năng nhìn thấy phương thức, cách gọi nội bộ và cấu hình framework vẫn quan trọng. Không nên chọn class-based proxy chỉ để làm một test `verify` trên class cụ thể chạy được.

## 3. AOP advice thực sự nằm ở đâu trong đường gọi?

Những cơ chế phổ biến của Spring có thể sử dụng proxy-based interception:

- `@Transactional`: mở, tham gia, commit hoặc rollback transaction theo chính sách.
- `@Cacheable`: kiểm tra cache trước khi thực thi method và lưu kết quả theo cấu hình.
- `@Async`: chuyển lời gọi sang executor nếu proxy và cấu hình async có hiệu lực.
- `@PreAuthorize`: kiểm tra method security khi Spring Security được cấu hình tương ứng.
- `@Aspect` với `@Before`, `@AfterReturning`, `@Around`: advice tùy biến.

Điểm chung: **lời gọi phải đi qua proxy và khớp điều kiện advice**. Nếu test tạo SUT bằng `new DefaultCheckoutService(...)` rồi gọi method, **không có Spring AOP proxy** tham gia, trừ khi chính bạn đã xây một cơ chế interception khác.

Điều này **không làm unit test thuần Mockito trở nên vô ích**. Nó chỉ xác định đúng phạm vi chứng minh:

- Unit test không bật Spring kiểm tra **logic nghiệp vụ của class** với dependencies giả.
- Spring context test kiểm tra thêm **wiring, proxy và advice**.
- Integration test ở tầng hạ tầng có thể cần kiểm tra **transaction thực với database**, HTTP, cache hoặc security thật.

### Phân biệt “advice đã chạy” và “hiệu ứng hạ tầng thật đã đúng”

Ví dụ một test gọi qua bean proxy rồi thấy interceptor `@Around` được chạy. Điều đó **chưa tự chứng minh** transaction đã commit đúng trên database hay rollback tất cả tác vụ. Nếu yêu cầu là tính nguyên tử dữ liệu, cần kiểm tra ở tầng có transaction manager và nguồn dữ liệu phù hợp.

## 4. Hai kiểu test khác nhau, hai kết luận khác nhau

### 4.1. Unit test thuần Mockito: không kiểm thử Spring AOP

```java
@ExtendWith(MockitoExtension.class)
class QuoteServiceUnitTest {
    @Mock PriceCatalog prices;
    @InjectMocks DefaultQuoteService sut;

    @Test
    void tinh_tien_dung() {
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        Quote result = sut.quote("ORD-17", "BOOK", 2);

        assertEquals(new BigDecimal("250.00"), result.amount());
        verify(prices).unitPrice("BOOK");
    }
}
```

Đây là **mẫu minh họa**; các interface và kiểu `Quote` được định nghĩa đầy đủ ở mục 6. `MockitoExtension` tạo mock và có thể inject vào SUT. Nó **không tự khởi động Spring ApplicationContext**, không tạo transaction proxy và không chứng minh advice có chạy.

Không bắt buộc dùng `@InjectMocks`; tạo constructor bằng tay:

```java
DefaultQuoteService sut = new DefaultQuoteService(prices);
```

thường rõ phụ thuộc hơn. `@InjectMocks` cũng không thay thế dependency injection của Spring và không phải cách để xác nhận Spring đã cấu hình proxy đúng.

### 4.2. Spring test: gọi chính bean proxy

```java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = TestConfig.class)
class QuoteServiceAopTest {

    @Autowired QuoteService service;

    @Test
    void goi_qua_proxy() {
        assertTrue(AopUtils.isAopProxy(service));
        // Stub bean phụ thuộc; gọi service và assert advice.
    }
}
```

Spring Test khởi tạo context theo cấu hình, inject bean vào test; nếu bean có AOP advice thì lời gọi từ test tới `service` có thể đi qua proxy.

**Không kết luận có proxy chỉ vì có `@SpringBootTest` hay `@ContextConfiguration`.** Phải có advisor, aspect và cấu hình kích hoạt phù hợp. Một bean không có advisor áp dụng được có thể vẫn là instance thường.

## 5. Quy tắc chọn object để verify

Khi một test dùng Spring + Mockito, hãy hỏi **đối tượng nào thực sự là Mockito mock hoặc spy**.

| Đối tượng test đang giữ | Có nên `Mockito.verify(object)`? | Cách quan sát ưu tiên |
| --- | --- | --- |
| Mockito mock của `PriceCatalog` được inject vào SUT | Có. | `verify(prices).unitPrice("BOOK")`. |
| Mockito mock của cổng audit/email/payment | Có. | Verify request đã gửi; dùng captor khi cần nhiều field. |
| Spring AOP proxy bình thường của SUT thật | **Không mặc định.** | Gọi proxy, assert kết quả; verify mock ở ranh giới hoặc hiệu ứng advice. |
| Target thật không phải Mockito spy | Không. | Assert hành vi/state qua API công khai. |
| Mockito spy thật sự, được Spring sử dụng phù hợp | Có, trên **đúng instance spy**. | Chỉ verify những tương tác thật sự là hợp đồng. |
| Target nằm sau proxy nhiều tầng | Không thể suy từ tên field. | Chẩn đoán proxy/target, chỉ unwrap khi có nhu cầu và điều kiện an toàn. |

Dùng Mockito để kiểm tra:

```java
import org.mockito.Mockito;

boolean mock = Mockito.mockingDetails(object).isMock();
boolean spy = Mockito.mockingDetails(object).isSpy();
```

Dùng Spring AOP để kiểm tra:

```java
boolean springProxy = AopUtils.isAopProxy(object);
```

Đây là **hai câu hỏi độc lập**. Một đối tượng có thể liên quan cả Spring proxy lẫn Mockito spy trong cấu hình test phức tạp. Vì vậy `AopUtils.isAopProxy(object)` không thay cho `Mockito.mockingDetails(object).isMock()`.

## 6. Ví dụ đầy đủ: JUnit 5 + Spring AOP + Mockito

Ví dụ Java 17+ này minh họa một test **có Spring context thật nhưng không cần Spring Boot**:

- `QuoteService` là **interface**.
- `DefaultQuoteService` là **SUT thật**, tính tiền dựa trên `PriceCatalog`.
- `PriceCatalog` là Mockito mock được đăng ký thành Spring bean.
- `AuditPort` là Mockito mock được đăng ký thành Spring bean.
- `QuoteAdvice` là aspect thật, ghi nhận một hiệu ứng vào `AuditPort` trước khi method `quote(...)` chạy.
- Test inject `QuoteService` qua Spring, xác minh **đây là AOP proxy**, assert kết quả của SUT và verify lời gọi được gửi đến hai mock phụ thuộc.

Cần có Spring Context, Spring AOP, Spring Test, AspectJ runtime/weaver tương thích, JUnit Jupiter và Mockito. Đoạn dưới đây trình bày trong một file test Java 17+ duy nhất:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mockito;

import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.EnableAspectJAutoProxy;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = SpringProxyQuoteTest.TestConfig.class)
class SpringProxyQuoteTest {

    interface PriceCatalog {
        BigDecimal unitPrice(String sku);
    }

    interface AuditPort {
        void record(String event, String orderId);
    }

    interface QuoteService {
        Quote quote(String orderId, String sku, int quantity);
    }

    record Quote(String orderId, BigDecimal amount) { }

    static final class DefaultQuoteService implements QuoteService {
        private final PriceCatalog prices;

        DefaultQuoteService(PriceCatalog prices) {
            this.prices = prices;
        }

        @Override
        public Quote quote(
                String orderId, String sku, int quantity) {
            if (orderId == null || orderId.isBlank()
                    || sku == null || sku.isBlank()
                    || quantity <= 0) {
                throw new IllegalArgumentException("invalid quote");
            }

            BigDecimal unitPrice = prices.unitPrice(sku);
            BigDecimal total = unitPrice.multiply(
                    BigDecimal.valueOf(quantity));
            return new Quote(orderId, total);
        }
    }

    @Aspect
    public static class QuoteAdvice {
        private final AuditPort audit;

        public QuoteAdvice(AuditPort audit) {
            this.audit = audit;
        }

        // bean(...) là pointcut designator của Spring AOP.
        // Chỉ nhắm đến bean quoteService.
        @Around("bean(quoteService) && execution(* *(..))")
        public Object around(ProceedingJoinPoint joinPoint)
                throws Throwable {
            // Demo: QuoteService chỉ công khai một method nghiệp vụ.
            String orderId = (String) joinPoint.getArgs()[0];
            audit.record("quote-enter", orderId);

            // Phải proceed để chạy logic SUT thật.
            return joinPoint.proceed();
        }
    }

    @Configuration
    @EnableAspectJAutoProxy(proxyTargetClass = false)
    public static class TestConfig {
        @Bean
        PriceCatalog priceCatalog() {
            return Mockito.mock(PriceCatalog.class);
        }

        @Bean
        AuditPort auditPort() {
            return Mockito.mock(AuditPort.class);
        }

        @Bean
        QuoteService quoteService(PriceCatalog prices) {
            return new DefaultQuoteService(prices);
        }

        @Bean
        QuoteAdvice quoteAdvice(AuditPort audit) {
            return new QuoteAdvice(audit);
        }
    }

    @Autowired
    QuoteService service;

    @Autowired
    PriceCatalog prices;

    @Autowired
    AuditPort audit;

    @Test
    void goi_qua_proxy_chay_advice_va_logic_nghiep_vu() {
        // Arrange: chỉ stub cổng dữ liệu, không mock SUT.
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        // Act: gọi bean Spring đã inject, không tự new SUT.
        Quote actual = service.quote("ORD-17", "BOOK", 2);

        // Assert: code nghiệp vụ thật đã tính số tiền.
        assertAll("quote",
                () -> assertEquals("ORD-17", actual.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.amount())
        );

        // Quan sát proxy: trong cấu hình này ưu tiên JDK proxy.
        assertTrue(AopUtils.isAopProxy(service));
        assertTrue(AopUtils.isJdkDynamicProxy(service));

        // Spring AOP proxy bình thường không phải Mockito mock.
        assertFalse(Mockito.mockingDetails(service).isMock());

        // Verify mock ở ranh giới phụ thuộc.
        verify(prices).unitPrice("BOOK");

        // Hiệu ứng audit chứng minh advice quanh lời gọi đã chạy.
        verify(audit).record("quote-enter", "ORD-17");
    }
}
```

### Vì sao cấu hình này tạo proxy?

- `@Configuration` khai báo các bean trong ApplicationContext của test.
- `@EnableAspectJAutoProxy(proxyTargetClass = false)` bật cơ chế Spring AOP theo cấu hình minh họa.
- `@Aspect` cùng pointcut `bean(quoteService)` tạo advice áp dụng cho bean có tên `quoteService`.
- Bean được khai báo theo interface `QuoteService`, nên trong cấu hình tối giản này Spring có thể dùng **JDK dynamic proxy**. Assertion `AopUtils.isJdkDynamicProxy(service)` là đặc trưng của cấu hình test này, **không nên copy thành kỳ vọng cố định cho mọi ứng dụng Spring**.

### Vì sao verify `AuditPort` mà không verify `service`?

`service` là **Spring AOP proxy thật**. Nó không tự là Mockito mock/spy; `verify(service).quote(...)` không phải cách thích hợp để chứng minh advice chạy.

`audit` là **Mockito mock** có method `record(...)` được aspect thật gọi. Vì thế:

```java
verify(audit).record("quote-enter", "ORD-17");
```

là một bằng chứng cụ thể rằng **advice đã thực hiện hiệu ứng dự kiến**. Đồng thời:

```java
verify(prices).unitPrice("BOOK");
```

cho thấy **SUT thật** đã dùng catalog mock. Test không cần biết Spring đã đặt bao nhiêu interceptor vào chain nội bộ.

### Tại sao ví dụ chỉ có một `@Test`?

Hai mock được tạo trực tiếp bởi các phương thức `@Bean`, trong khi Spring Test **có thể cache ApplicationContext giữa nhiều phương thức test**. Nếu dùng cùng context trong nhiều test, các mock đó cũng có thể mang lịch sử stubbing/invocation từ lần trước; MockitoExtension không tự quản lý reset cho các mock thủ công này.

Ví dụ giữ một test chính để minh họa chính xác cơ chế. Trong suite thực tế với nhiều test, nên dùng **hỗ trợ Mockito bean của Spring Test phù hợp với phiên bản**, chính sách reset được framework quản lý, hoặc một chiến lược cách ly context được cân nhắc rõ về hiệu năng. Không chia sẻ mock mutable một cách vô tình.

## 7. Bean gốc, target và proxy: quan sát kiểu đối tượng thế nào?

Trong một Spring context có AOP, có thể phân biệt:

```java
assertTrue(AopUtils.isAopProxy(service));

Class<?> targetClass =
        AopUtils.getTargetClass(service);
```

`targetClass` mô tả **kiểu triển khai** ẩn sau proxy. Nó **không phải** một instance để đem vào `Mockito.verify`.

Nếu cần chẩn đoán proxy, có thể xem thêm API như:

```java
AopUtils.isJdkDynamicProxy(service);
AopUtils.isCglibProxy(service);
```

Những API này hữu ích để giải thích vì sao:

- Inject theo interface thành công nhưng cast sang implementation thất bại.
- Một method không được advise do giới hạn proxy/visibility.
- Test thấy bean bị bọc bởi Spring thay vì class mong đợi.

**Đừng biến các kiểm tra kiểu proxy thành mục tiêu của mọi unit test.** Nếu ứng dụng đổi cấu hình JDK proxy sang class-based proxy nhưng hành vi vẫn đúng, test nghiệp vụ thông thường không nên thất bại chỉ vì loại proxy khác.

### `AopTestUtils` khi thực sự cần tìm target instance

Spring Test có tiện ích:

```java
import org.springframework.test.util.AopTestUtils;

Object target =
        AopTestUtils.getUltimateTargetObject(service);
```

Mục đích là **lấy target phía sau AOP proxy** trong các tình huống kiểm thử/chẩn đoán được hỗ trợ. Cần đặc biệt thận trọng:

1. Phân biệt **kiểu target** từ `AopUtils.getTargetClass(...)` với **instance target** từ `AopTestUtils`.
2. Không mặc định rằng target là Mockito mock hoặc spy.
3. Việc unwrap nhiều tầng proxy có giới hạn; với `TargetSource` không tĩnh hoặc proxy scoped/dynamic, đừng giả định có thể lấy một target singleton ổn định. Cách unwrap không phù hợp có thể dẫn tới hành vi không mong muốn.
4. **Không gọi method nghiệp vụ trực tiếp trên target** nếu test đang muốn kiểm tra AOP advice: gọi target có thể **bỏ qua proxy**.
5. Không dùng unwrap chỉ để kiểm tra mọi field private của SUT; hãy ưu tiên API công khai và hiệu ứng quan sát được.

## 8. Spy và AOP: verify đúng instance, không suy đoán

Một tình huống khó là **Spring bean vừa được AOP proxy hóa, vừa có Mockito spy**. Trong các framework/test setup có hỗ trợ spy bean, spy có thể nằm **bên dưới một Spring AOP proxy** hoặc được xử lý qua một cơ chế bọc phù hợp.

Trong tình huống đó, biến `@Autowired service` và object thực sự được Mockito theo dõi **có thể không đồng nhất**. Khi gọi:

```java
verify(service).quote("ORD-17", "BOOK", 2);
```

test có thể thất bại vì `service` là Spring proxy không phải Mockito spy.

Một quy trình chẩn đoán thận trọng:

```java
Object exposedBean = service;

boolean isSpringProxy = AopUtils.isAopProxy(exposedBean);
boolean exposedIsMockitoMock =
        Mockito.mockingDetails(exposedBean).isMock();

// Chỉ khi có lý do và target source phù hợp:
Object target = AopTestUtils.getUltimateTargetObject(exposedBean);
boolean targetIsSpy = Mockito.mockingDetails(target).isSpy();
```

Nếu `targetIsSpy` là `true`, bạn có thể cân nhắc verify trên **đúng instance spy** (sau khi cast về kiểu phù hợp). Nhưng **không tự động unwrap để verify tất cả mọi method nội bộ**: test sẽ ràng buộc vào implementation và dễ gãy khi refactor.

### Ví dụ giả định sau khi đã xác nhận target thật sự là spy

```java
// Chỉ minh họa trong một test đã cài đặt spy bean đúng cách.
Object targetObject = AopTestUtils.getUltimateTargetObject(service);

if (!Mockito.mockingDetails(targetObject).isSpy()) {
    throw new AssertionError("AOP target is not a Mockito spy");
}

DefaultQuoteService targetSpy = (DefaultQuoteService) targetObject;

// Đã gọi service.quote(...) QUA PROXY trước đó:
verify(targetSpy).quote("ORD-17", "BOOK", 2);
```

**Không dùng đoạn này với ví dụ mục 6:** trong ví dụ đó, target `DefaultQuoteService` là object thật, **không phải Mockito spy**, nên điều kiện phía trên sẽ thất bại đúng như dự kiến. Đoạn này chỉ giải thích cách xác nhận mình đang verify đúng đối tượng khi test thực sự cấu hình spy bean.

### Vì sao không mặc định spy cả SUT?

Nếu mục tiêu là biết SUT tính tiền đúng, `assertEquals(...)` trên `Quote` thường bền hơn việc verify `DefaultQuoteService.quote(...)`. Nếu muốn biết advice chạy, verify mock `AuditPort` hoặc một hiệu ứng advice có ý nghĩa. Spy SUT là kỹ thuật đặc biệt cho legacy hoặc characterization test, không phải bước bắt buộc trong mọi test Spring.

## 9. `@MockitoBean`, `@MockitoSpyBean` và các API Spring Boot cũ

Trong các thế hệ Spring Test gần đây, hệ sinh thái cung cấp annotation để **đưa Mockito mock/spy vào ApplicationContext**. Tên annotation và cách hoạt động phụ thuộc phiên bản Spring Framework / Spring Boot mà dự án đang sử dụng.

| Công cụ | Vai trò | Điểm cần lưu ý |
| --- | --- | --- |
| `@Mock` của Mockito | Tạo mock do test quản lý; **không tự thay Spring bean**. | Hữu ích trong unit test thuần Mockito. |
| `@InjectMocks` của Mockito | Tìm cách inject mock vào object được tạo cho test. | Không tạo Spring context hay AOP proxy. |
| `@MockitoBean` của Spring Test | Override/thay một bean trong test ApplicationContext bằng Mockito mock, ở phiên bản hỗ trợ. | Phù hợp để cô lập dependency của **SUT thật**. |
| `@MockitoSpyBean` của Spring Test | Bọc bean hiện có bằng spy theo cơ chế hỗ trợ, ở phiên bản hỗ trợ. | Kiểm tra quan hệ spy/proxy và giới hạn của bean cần bọc. |
| `@MockBean` / `@SpyBean` của Spring Boot test ở phiên bản cũ | Cơ chế test mock/spy bean của Boot. | Kiểm tra lộ trình deprecation/thay thế theo phiên bản trước khi áp dụng. |

Không nên trộn các annotation cũ và mới mà không biết phiên bản đang chạy. Ví dụ một codebase Spring Boot lâu năm dùng `@MockBean`; dự án nâng cấp có thể chuyển sang `@MockitoBean` theo hỗ trợ của Spring Test và migration guide tương ứng.

### Mẫu sử dụng khi dự án hỗ trợ `@MockitoBean`

```java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = ProductionConfig.class)
class QuoteWiringTest {
    @Autowired QuoteService service;

    @MockitoBean PriceCatalog prices;
    @MockitoBean AuditPort audit;

    @Test
    void behavior() {
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        Quote result = service.quote("ORD-17", "BOOK", 2);

        assertEquals(new BigDecimal("250.00"), result.amount());
        verify(audit).record("quote-enter", "ORD-17");
    }
}
```

Đây là **mẫu tích hợp theo phiên bản**, không phải file tự chứa của mục 6: `ProductionConfig` phải khai báo SUT và aspect; cần import annotation `org.springframework.test.context.bean.override.mockito.MockitoBean` ở những phiên bản Spring Test hỗ trợ. Các mock override được Spring Test quản lý theo chính sách tương ứng, khác với việc đăng ký thủ công `Mockito.mock(...)` trong `@Bean`.

**Đừng thay chính bean `QuoteService` bằng `@MockitoBean` nếu mục tiêu là kiểm tra logic hoặc AOP advice của nó.** Khi đó SUT thật bị thay, và các lời gọi có thể không còn chạy implementation hay proxy chain như trong môi trường sản phẩm.

### Khi nào `@MockitoSpyBean` hợp lý?

Dùng spy bean khi bạn thực sự cần để **method thật chạy** và đồng thời theo dõi một tương tác, chẳng hạn một characterization test cho lớp legacy. Nhưng với bean có `@Transactional`, `@Cacheable` hoặc `@Async`, hãy kiểm tra bean nào đang được bọc, loại proxy nào được expose và liệu stubbing có làm thay đổi behavior bạn đang muốn thử.

Các ràng buộc về singleton/bean selection, target resolution và reset policy cần được đọc theo phiên bản Spring sử dụng; không tự suy rằng mọi scoped bean hoặc prototype bean đều có thể spy bằng cùng một cách.

## 10. Self-invocation: gọi từ `this` có thể bỏ qua AOP

Đây là nguồn nhầm lẫn lớn trong các test Spring.

```java
@Service
class InvoiceService {
    public void process(String orderId) {
        // Gọi phương thức khác trên chính object hiện tại.
        this.persistInvoice(orderId);
    }

    @Transactional
    public void persistInvoice(String orderId) {
        // Ghi database...
    }
}
```

Nếu ứng dụng dùng **Spring AOP proxy-based transaction management**, caller bên ngoài đi qua proxy để gọi `process(...)`; nhưng lời gọi `this.persistInvoice(...)` bên trong target **không đi lại qua proxy**. Do đó advice gắn riêng với `persistInvoice(...)` có thể không được áp dụng cho self-invocation.

```mermaid
flowchart TD
    E[Caller ngoài] --> P[Spring proxy]
    P -->|process| T[InvoiceService target]
    T -->|this.persistInvoice| I[persistInvoice trên cùng target]
    I -.->|Không quay lại proxy| T
    X[Caller ngoài gọi persistInvoice] --> P
    P -->|Advice phù hợp rồi gọi target| I
```

### Vì sao test Mockito thuần không phát hiện?

Trong unit test:

```java
InvoiceService sut = new InvoiceService();
sut.process("ORD-99");
```

không có proxy nên test chỉ kiểm tra code Java thật. Kể cả khi test thấy repository `save(...)` được gọi, điều đó **không chứng minh `@Transactional` đã mở transaction**.

Ngay cả Spring context test cũng cần xác định **entry point**: gọi `process` khác với gọi `persistInvoice` từ bean proxy. Không nên chỉ nhìn annotation rồi suy rằng mọi lời gọi nội bộ đều được advise.

### Cách sửa thiết kế

- **Tách method có chính sách riêng sang một collaborator bean khác**, inject theo interface, gọi qua bean Spring.
- Nếu thích hợp, đặt transaction boundary ở **method công khai mà caller thực sự gọi qua proxy**.
- Nếu bắt buộc dùng cơ chế AOP khác (ví dụ weaving), phải hiểu cách hoạt động và kiểm thử riêng; không xem nó tương đương proxy mode.

Đừng mặc định giải pháp là inject chính proxy vào target rồi gọi qua self-reference: cách đó có thể tăng coupling, tạo vòng phụ thuộc và khiến thiết kế khó hiểu.

## 11. Transaction, cache, security và async: mỗi cơ chế có một hợp đồng test khác nhau

| Cơ chế | Điều cần kiểm tra | Tránh kết luận sai |
| --- | --- | --- |
| `@Transactional` | Transaction boundary đúng, rollback/commit theo yêu cầu, tương tác DB nếu quan trọng. | Verify repository `save` **không** chứng minh commit thành công. |
| `@Cacheable` | Lần gọi lặp lại dùng cache hay không, theo key/condition/TTL cần thiết. | Unit test gọi object thật bằng `new` không chứng minh caching AOP. |
| `@PreAuthorize` | Người dùng được phép/bị từ chối qua method security đúng cách. | Test trực tiếp target có thể bỏ qua security proxy. |
| `@Async` | Lời gọi qua proxy dùng executor được cấu hình; completion và exception được kiểm soát. | Gọi method nội bộ qua `this` có thể chạy đồng bộ thay vì được intercept. |
| `@Around` tùy biến | Advice chạy trước/sau, xử lý kết quả hoặc lỗi đúng theo hợp đồng. | `AopUtils.isAopProxy` chỉ chứng minh có proxy, **không chứng minh một advice cụ thể đã chạy**. |

Nếu yêu cầu là transaction thật, test nên sử dụng nguồn dữ liệu và transaction manager phù hợp. Nếu yêu cầu là logic tính tiền, unit test thuần Mockito thường đủ. Mục tiêu quyết định **có cần Spring context hay không**, không phải vì mọi test trong dự án Spring đều phải dùng `@SpringBootTest`.

## 12. Quan sát đối số qua `ArgumentCaptor` khi SUT nằm sau proxy

Captor hoạt động tốt **trên mock của dependency**, kể cả khi SUT được gọi qua Spring proxy:

```java
interface PaymentPort {
    void charge(ChargeRequest request);
}

record ChargeRequest(
        String orderId, BigDecimal amount, String currency) { }
```

Giả sử `PaymentPort` là Mockito mock được Spring inject vào target thật:

```java
ArgumentCaptor<ChargeRequest> captor =
        ArgumentCaptor.forClass(ChargeRequest.class);

// Act đã gọi SUT qua Spring proxy.
verify(payment).charge(captor.capture());

ChargeRequest sent = captor.getValue();

assertAll("payment request",
        () -> assertEquals("ORD-17", sent.orderId()),
        () -> assertEquals(
                new BigDecimal("250.00"), sent.amount()),
        () -> assertEquals("VND", sent.currency())
);
```

Đây là **ví dụ biến thể** với dependency `PaymentPort`, khác với `PriceCatalog`/`AuditPort` ở mục 6. Điều quan trọng: test **không cần bóc proxy của SUT** để biết nó đã gửi gì; chỉ cần verify mock đúng ở ranh giới nghiệp vụ.

Nếu cần kiểm tra một thuộc tính ngắn của request, `argThat(...)` cũng đủ. Nếu muốn kiểm tra request có equals theo giá trị, `verify(payment).charge(expected)` còn gọn hơn. Không dùng captor chỉ để chứng minh nó hoạt động.

### Khi dependency cũng là AOP proxy thì sao?

Nếu `payment` được expose như một Spring proxy quanh một Mockito mock, `Mockito.verify(payment)` không nhất thiết hợp lệ vì biến được inject có thể là proxy thường. Cần xác nhận object nào Mockito thật sự quản lý, hoặc tổ chức cấu hình test để việc inject/verification rõ ràng hơn.

Đừng unwrap tùy tiện proxy của một bean có `TargetSource` động chỉ để gọi `verify`. Trong phần lớn test, cách ổn định hơn là **thay mock ở ranh giới không bị bọc**, hoặc assert hiệu ứng quan sát được ở tầng phù hợp.

## 13. Tại sao không nên `verify` mọi lời gọi của Spring proxy?

Một đoạn test dễ bị over-specify:

```java
verify(spyService).quote("ORD-17", "BOOK", 2);
verify(spyService).validateInput(...);
verify(spyService).mapResult(...);
verifyNoMoreInteractions(spyService);
```

Ngay cả khi `spyService` thực sự là Mockito spy hợp lệ, verification như vậy vẫn khóa test vào cách implementation chia helper. Nếu refactor nội bộ mà đầu ra và hiệu ứng đúng, test có thể thất bại vô ích.

Hãy ưu tiên:

1. **Assert kết quả trả về** của SUT thật.
2. **Verify hiệu ứng nghiệp vụ** (gửi lệnh thanh toán, ghi audit, publish event).
3. **Nếu mục tiêu là AOP**, kiểm tra hiệu ứng của advice, transaction/cache/security theo đúng cơ chế.
4. **Chỉ kiểm tra loại proxy hay số lượng interceptor** trong một test đặc biệt dành cho cấu hình/wiring, không trải rộng khắp unit test.

`verifyNoMoreInteractions` có thể hữu ích khi mọi lời gọi thừa trên một cổng thực sự bị cấm, nhưng không nên đặt lên spy của SUT sau mọi test.

## 14. Những sai lầm thường gặp và cách sửa

| Tình huống | Vì sao nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| Gọi `verify(service)` với Spring proxy thông thường. | Proxy không phải Mockito mock. | Verify dependency mock hoặc xác minh effect của advice. |
| Tạo `@Mock Service` rồi coi đã kiểm thử `@Transactional`. | Logic Service và Spring proxy có thể không chạy. | Dùng bean Spring thật và test transaction ở tầng thích hợp. |
| Tạo `new Service(...)` rồi chờ `@Cacheable` hoạt động. | Không có Spring proxy trong lời gọi. | Gọi bean được inject từ context đã bật caching. |
| Unwrap target và gọi method trực tiếp. | Có thể bỏ qua AOP. | Gọi proxy khi kiểm tra behavior AOP. |
| Cast JDK proxy sang class triển khai. | Proxy có thể chỉ implement interface. | Inject/call theo interface. |
| Verify spy không phải object được Spring dùng. | History nằm trên object khác. | Xác minh identity và Mockito mocking details. |
| Đặt mọi mock ở field `@Mock` và tưởng Spring tự inject. | MockitoExtension không thay Spring bean trong context. | Dùng bean override annotation hoặc cấu hình mock bean có chủ đích. |
| Dùng `@MockitoBean` thay SUT. | SUT thật bị mock đi. | Mock cổng phụ thuộc, giữ SUT thật. |
| Test `this.method()` như lời gọi qua proxy. | Self-invocation bỏ qua proxy-based advice. | Tách collaborator hoặc chọn boundary ngoài đúng. |
| Coi `AopUtils.isAopProxy` là bằng chứng transaction commit. | Có proxy nhưng advice/DB có thể khác kỳ vọng. | Test hiệu ứng thực theo hợp đồng. |
| Dùng `Mockito.reset(...)` tràn lan trên bean mock dùng chung. | Có thể che lịch sử invocation và làm test phụ thuộc order. | Dùng Spring Test mock management/reset hoặc isolate fixture. |
| Giữ mock thủ công trong cached context qua nhiều test mà không quản lý. | Stubbing và interaction history có thể rò. | Quản lý vòng đời/reset phù hợp phiên bản hoặc context isolation. |
| Cố spy class có constructor I/O phức tạp. | Spy có thể kích hoạt logic thật và tài nguyên ngoài. | Tách adapter/factory và inject mock/fake. |
| Verify thứ tự AOP advisors khi không thuộc hợp đồng. | Advice chain có thể đổi cấu hình mà behavior vẫn đúng. | Chỉ assert order khi thứ tự là yêu cầu thực. |

## 15. Quy trình chẩn đoán khi test nhìn thấy “sai” bean

Giả sử test gặp `NotAMockException` hoặc `ClassCastException`:

**Bước 1 — Xác định object test thật sự cầm.**

```java
Object bean = service;
boolean isProxy = AopUtils.isAopProxy(bean);
boolean isMockitoMock =
        Mockito.mockingDetails(bean).isMock();
boolean isMockitoSpy =
        Mockito.mockingDetails(bean).isSpy();
```

**Bước 2 — Xem kiểu proxy và target class.**

```java
boolean isJdk = AopUtils.isJdkDynamicProxy(bean);
boolean isCglib = AopUtils.isCglibProxy(bean);
Class<?> targetClass = AopUtils.getTargetClass(bean);
```

**Bước 3 — Xác định test định chứng minh gì.**

- Logic SUT? Gọi SUT thật và assert kết quả.
- Advice đã chạy? Quan sát hiệu ứng của aspect như audit mock.
- Transaction thật? Dùng Spring integration test với transaction/database thích hợp.
- Tương tác phụ thuộc? Verify **mock của dependency**.
- Spy bean? Xác nhận spy thật sự nằm ở đâu và test đã cấu hình đúng.

**Bước 4 — Kiểm tra gọi qua proxy hay target.**

Nếu code gọi `new Service(...)`, hay gọi `this.innerMethod()` ở target, có thể đã bỏ qua interception. Đừng thay dữ liệu stubbing nếu nguyên nhân là **đường gọi không đi qua Spring proxy**.

**Bước 5 — Rà soát context và mock lifecycle.**

Bean mock được đăng ký ở context nào? Spring Test có cache context không? Có hai bean cùng type hoặc qualifier làm test inject nhầm không? Có mock được tạo ở test nhưng SUT lại nhận bean khác không?

**Bước 6 — Sửa đúng tầng.**

Không dùng `lenient()` để chữa `NotAMockException`; cũng không bật `proxyTargetClass=true` chỉ để cast bean. Hãy đưa test về đúng object và đúng hợp đồng.

## 16. Một bảng quyết định theo mục tiêu kiểm thử

| Mục tiêu | Cách tiếp cận ưu tiên | Nên kiểm tra |
| --- | --- | --- |
| Tính tiền, validation, mapping trong service | JUnit 5 + MockitoExtension; inject dependency mock/fake. | Assertion trên value/exception; verify cổng cần thiết. |
| Spring có tạo proxy cho bean không? | Spring context nhỏ + AopUtils. | `isAopProxy`, loại proxy nếu cần. |
| Advice tùy biến có chạy không? | Gọi bean Spring qua proxy; mock cổng effect của aspect. | Hiệu ứng audit hoặc trạng thái công khai của advice. |
| Transaction commit/rollback thật | Spring integration test với DB/transaction manager phù hợp. | Dữ liệu commit/rollback; boundary thực. |
| Cache hoạt động qua advice | Spring cache test với cache manager phù hợp. | Hành vi cache theo key, expiry/eviction nếu thuộc yêu cầu. |
| Security method interceptor | Spring Security test đã bật method security. | Principal/authority đúng, denied/allowed. |
| SUT cần phát request ra cổng thanh toán | Mock cổng; `ArgumentCaptor`/`argThat` khi cần. | Amount, order ID, currency và số lần cần thiết. |
| Spy bean legacy bên dưới Spring proxy | Test cấu hình spy phù hợp và chẩn đoán target. | Chỉ verify spy instance đúng và tương tác quan trọng. |
| Cấu hình đang dùng self-invocation | Refactor collaborator hoặc thay boundary. | Advice chạy trên public entry point dự kiến. |

### Cân bằng tốc độ và độ tin cậy

- **Unit test không có Spring context** thường nhanh và ít phụ thuộc môi trường; phù hợp cho nhiều kịch bản nghiệp vụ.
- **Spring context test nhỏ** như `@ContextConfiguration` kiểm tra wiring/AOP với chi phí khởi tạo tương đối cao hơn.
- **`@SpringBootTest`** có thể phù hợp với integration scenario rộng, nhưng không phải yêu cầu mặc định để kiểm thử một phép nhân hoặc mapping.

Hãy dùng nhiều unit test cho logic và một số Spring integration test có mục tiêu rõ cho proxy/AOP. Khi test yêu cầu hệ thống ngoài, tách adapter hoặc dùng test environment được kiểm soát.

## 17. Checklist trước khi gửi bài test vào code review

1. **SUT là object thật?** Đừng thay bean đang muốn kiểm tra bằng Mockito mock.
2. **Test có cần Spring AOP không?** Nếu không, ưu tiên unit test thuần.
3. **Nếu cần AOP, test đã gọi bean từ Spring context qua proxy chưa?**
4. **Bean là JDK proxy hay class-based proxy?** Chỉ kiểm tra khi cần; đừng cast liều.
5. **`Mockito.verify` có được gọi trên đúng Mockito mock/spy không?**
6. **Target đã bị unwrap?** Không gọi target trực tiếp nếu cần kiểm tra advice.
7. **Có self-invocation hay method private/final làm advice không chạy không?**
8. **Mock của dependency thực sự được inject vào target chưa?** Không giả định field `@Mock` tự thay bean.
9. **Annotation mock/spy bean phù hợp phiên bản Spring Test/Boot chưa?**
10. **Stubbing được giới hạn theo nhánh test chưa?** Tránh reset/lenient để che setup sai.
11. **Có assertion kết quả nghiệp vụ trước khi verify tương tác không?**
12. **Có bằng chứng hiệu ứng của advice?** Đừng chỉ assert `isAopProxy`.
13. **Có kiểm tra dữ liệu request bằng captor/matcher đúng mức không?**
14. **Test context có được cách ly hoặc quản lý reset mock đúng vòng đời không?**
15. **Không kiểm tra quá chặt proxy type hoặc advice order** trừ khi nó là hợp đồng.
16. **Nếu cần transaction/cache/security thật, có test đúng tầng tích hợp không?**

## 18. Câu hỏi tự kiểm tra

**1. `@Autowired CheckoutService service` có đảm bảo `service` là instance trực tiếp của `DefaultCheckoutService` không?**  
Không. Nếu Spring AOP áp dụng, bean có thể là proxy. Với JDK dynamic proxy, biến có thể implement `CheckoutService` mà không có kiểu `DefaultCheckoutService`.

**2. Có thể gọi `verify(service).checkout(...)` trên Spring AOP proxy thông thường không?**  
Không theo mặc định. `verify` cần đối tượng do Mockito quản lý; proxy Spring thông thường không phải Mockito mock. Hãy assert kết quả và verify dependency mock hoặc hiệu ứng advice.

**3. `AopUtils.isAopProxy(service)` chứng minh điều gì?**  
Nó cho biết bean là Spring AOP proxy. Nó không tự chứng minh một advice cụ thể đã chạy, transaction đã commit hay cache đã được dùng.

**4. Vì sao unit test với `new DefaultQuoteService(prices)` không kiểm thử `@Transactional`?**  
Vì không có Spring context/proxy tham gia. Unit test kiểm tra logic Java của class, không phải transaction advice của Spring.

**5. `AopUtils.getTargetClass(service)` có trả về target instance không?**  
Không. Nó trả thông tin kiểu target. Khi thật sự cần chẩn đoán instance target, Spring Test có `AopTestUtils`, nhưng phải cân nhắc nguồn target và không gọi trực tiếp nếu muốn kiểm tra AOP.

**6. Vì sao có thể thấy `NotAMockException` dù service là proxy?**  
Vì proxy của Spring không nhất thiết là Mockito mock. “Là proxy” và “là mock” là hai thuộc tính độc lập.

**7. Nếu test thay `QuoteService` bằng `@MockitoBean`, việc gì bị mất?**  
Implementation thật của SUT không chạy trong lời gọi mock thông thường; test không còn chứng minh logic/transaction advice của service thật. Nên thay dependency như `PriceCatalog`.

**8. `@MockitoBean` có hoạt động ở mọi phiên bản Spring/Boot không?**  
Không. API phụ thuộc phiên bản. Dự án có thể dùng `@MockBean` ở những phiên bản Boot cũ; cần đối chiếu dependency và hướng dẫn migration tương ứng.

**9. `this.persistInvoice()` trong cùng target có đi qua Spring AOP proxy không?**  
Trong mô hình Spring AOP proxy-based thông thường, **không**. Self-invocation bỏ qua proxy, nên advice gắn riêng với method đó có thể không chạy.

**10. Test nên quan sát điều gì để chứng minh aspect `@Around` trong ví dụ đã chạy?**  
Kiểm tra hiệu ứng `audit.record("quote-enter", "ORD-17")` trên Mockito mock, đồng thời assert đầu ra do SUT tính toán và gọi qua Spring proxy.

**11. Nếu proxy là JDK dynamic proxy, cast sang implementation có luôn an toàn không?**  
Không. Inject theo interface. Chỉ cast khi runtime type thực sự cho phép và có lý do chính đáng.

**12. Vì sao không nên verify mọi helper trên spy của SUT?**  
Vì test bị buộc vào chi tiết triển khai. Đổi helper hoặc refactor nội bộ có thể làm test thất bại dù đầu ra và hiệu ứng nghiệp vụ không đổi.

**13. Khi Spring cache ApplicationContext giữa các test, mock đăng ký thủ công bằng `@Bean` có thể gặp vấn đề gì?**  
Mock có trạng thái stubbing và invocation history; nếu không được quản lý reset/cách ly, test sau có thể thấy lời gọi của test trước. Hãy dùng cơ chế Spring Test phù hợp hoặc thiết kế fixture độc lập.

**14. `@Transactional` và `@Cacheable` có thể được kiểm thử đầy đủ chỉ bằng Mockito verify repository không?**  
Không. Verification repository chỉ cho biết lời gọi đã xảy ra, không chứng minh transaction commit, rollback hoặc cache hit. Cần kiểm tra tác dụng thực của cơ chế tương ứng ở tầng phù hợp.

**15. Có nên luôn dùng `@SpringBootTest` cho unit test trong ứng dụng Spring không?**  
Không. Unit test logic thường đủ với JUnit 5 + Mockito; sử dụng Spring context khi mục tiêu là wiring, proxy, AOP hoặc hợp đồng tích hợp.

**Kết luận:** Trong ứng dụng Spring, **bean được inject có thể là AOP proxy**, khác với **target thực thi logic thật** và khác với **Mockito mock/spy**. Hãy dùng `AopUtils`/`Mockito.mockingDetails` để phân biệt đối tượng khi cần chẩn đoán, gọi **bean qua proxy** nếu muốn kiểm tra advice, còn `verify` nên đặt trên **mock đúng ở ranh giới phụ thuộc**. Tránh gọi target trực tiếp hoặc self-invocation khi kỳ vọng AOP hoạt động, đừng thay SUT thật bằng mock, và chọn unit test hay Spring context test theo đúng điều cần chứng minh.
