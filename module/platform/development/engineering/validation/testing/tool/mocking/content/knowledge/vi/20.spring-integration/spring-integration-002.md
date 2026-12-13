# Phân biệt `@Mock` với bean thay thế trong `ApplicationContext`

## 1. Cùng là Mockito mock, nhưng khác nơi được sử dụng

Trong unit test Java, Mockito cho phép thay repository, HTTP client hoặc cổng thanh toán bằng một **mock** để lớp đang kiểm thử chạy mà không cần hạ tầng thật. Khi chuyển sang kiểm thử ứng dụng Spring, có một khác biệt rất quan trọng: **tạo mock trong lớp test không đồng nghĩa thay bean mà Spring đang inject vào service**.

Xét một service nhận dependency qua constructor:

~~~java
final class PaymentService {
    private final PaymentGateway gateway;

    PaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    boolean pay(String orderId, long amountCents) {
        if (orderId == null || orderId.isBlank()
                || amountCents <= 0L) {
            throw new IllegalArgumentException("Yêu cầu không hợp lệ");
        }
        return gateway.authorize(orderId, amountCents);
    }
}
~~~

Có hai kiểu kiểm thử thường gặp:

1. **Unit test Mockito thuần:** test tự tạo `PaymentService` bằng `new PaymentService(gatewayMock)`. `@Mock` là đủ vì test **tự truyền mock** vào service; không cần tạo Spring `ApplicationContext`.
2. **Spring context test:** Spring tạo `PaymentService` và inject bean `PaymentGateway` từ `ApplicationContext`. Muốn Spring inject mock thay bean thật, cần khai báo **bean override trong test context**, chẳng hạn `@MockitoBean` ở phiên bản Spring Framework hỗ trợ.

Điểm mấu chốt:

> `@Mock` tạo một đối tượng Mockito trong phạm vi test. Bean override tạo hoặc thay một **bean trong Spring ApplicationContext**, nhờ đó các bean khác được Spring dựng sẽ nhận đối tượng thay thế khi dependency injection diễn ra.

Hai công cụ có thể dùng cùng Mockito API như `when(...)` và `verify(...)`, nhưng chúng có **quyền sở hữu, cơ chế inject và chi phí khởi tạo khác nhau**.

Trong chương **Kết hợp Spring**, bài học này giúp chọn đúng công cụ để cô lập phụ thuộc, phân biệt unit test với context test, tránh verification nhầm mock instance và không làm test dễ vỡ chỉ vì đổi cấu hình Spring.

## 2. Bảng đối chiếu `@Mock`, `@MockitoBean` và `@MockBean`

| Tiêu chí | `@Mock` của Mockito | `@MockitoBean` của Spring Test | `@MockBean` của Spring Boot đời trước |
| --- | --- | --- | --- |
| Import | `org.mockito.Mock` | `org.springframework.test.context.bean.override.mockito.MockitoBean` | `org.springframework.boot.test.mock.mockito.MockBean` |
| Ai quản lý? | Mockito / `MockitoExtension` hoặc cơ chế khởi tạo Mockito. | Spring TestContext, qua cơ chế bean override. | Spring Boot Test trong các phiên bản có annotation này. |
| Có tự thay bean trong `ApplicationContext`? | **Không.** | **Có**, theo quy tắc tìm và override bean. | **Có**, theo cơ chế Spring Boot Test của phiên bản hỗ trợ. |
| Service được kiểm thử được tạo bởi | Thường `new` hoặc `@InjectMocks`. | Thường Spring tạo rồi `@Autowired` vào test. | Thường Spring tạo rồi `@Autowired` vào test. |
| Có cần nạp Spring context? | Không nếu chỉ dùng Mockito thuần. | Có, trong một kiểm thử có Spring TestContext. | Có, trong một kiểm thử có Spring Boot TestContext. |
| Dùng `when/verify` được không? | Có. | Có; đối tượng thay thế là Mockito mock. | Có; đối tượng thay thế là Mockito mock. |
| Thường dùng khi | Kiểm thử logic của một class và cô lập cộng tác viên. | Kiểm thử bean wiring, slice hoặc hành vi cần Spring context. | Dự án Spring Boot cũ hoặc code chưa chuyển sang API mới. |

### Lưu ý về phiên bản

`@MockitoBean` thuộc **Spring Framework TestContext từ Spring Framework 6.2**, và được dùng trong các dự án **Spring Boot 3.4+** có bộ dependency tương thích. `@MockBean` là API của Spring Boot được dùng phổ biến ở những phiên bản trước; từ Spring Boot 3.4, nó đã được **đánh dấu deprecated** để chuyển dần sang API của Spring Framework.

Vì vậy **không trộn các hướng dẫn của hai đời thư viện một cách máy móc**: ở dự án Boot cũ chưa có `@MockitoBean`, ví dụ dùng annotation mới sẽ không biên dịch. Ở dự án có Spring Framework 6.2+ thì ưu tiên `@MockitoBean` theo hướng dẫn phiên bản đang sử dụng. Các ví dụ chính trong bài chọn **Spring Boot 3.4.x / Spring Framework 6.2.x** để trình bày rõ một nền tảng cụ thể, không khẳng định đó là bộ phiên bản mới nhất.

## 3. Hai sơ đồ dependency injection rất khác nhau

### Mockito unit test: test tự điều khiển object graph

~~~text
JUnit + MockitoExtension
        |
        +--> @Mock PaymentGateway
        |
        +--> new PaymentService(gatewayMock)
                         |
                         v
                    gatewayMock

Không khởi động Spring ApplicationContext.
~~~

Test kiểm tra `PaymentService` thật, nhưng **không kiểm tra Spring có đăng ký bean hay inject đúng qualifier không**. Đây thường là lựa chọn nhanh, tập trung và đáng ưu tiên khi đối tượng chỉ có vài dependency rõ ràng.

### Spring context test: Spring điều khiển object graph

~~~text
Spring TestContext
        |
        v
ApplicationContext
        |
        +--> @Bean PaymentGateway [được @MockitoBean thay bằng mock]
        |
        +--> @Bean PaymentService
                 |
                 +--> constructor injection PaymentGateway
                           |
                           v
                       mock bean
        |
        +--> @Autowired PaymentService vào test
        +--> @MockitoBean PaymentGateway vào test
~~~

Test lúc này có thể kiểm tra cả **kết quả hành vi** lẫn **việc bean thực sự được nối với mock thay thế**. Đổi lại, việc tạo Spring context thường tốn kém hơn một unit test Mockito thuần.

**Đừng nhầm “Spring context đã nạp” với “kiểm thử tích hợp tất cả hạ tầng thật”**: nếu đã thay `PaymentGateway` bằng mock, test không gọi gateway thật và không chứng minh adapter thanh toán thực tế hoạt động đúng.

## 4. Unit test thuần: `@Mock` là đủ

Ví dụ sau là một file test độc lập, không cần Spring:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class PaymentServiceUnitTest {

    interface PaymentGateway {
        boolean authorize(String orderId, long amountCents);
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        boolean pay(String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0) {
                throw new IllegalArgumentException(
                    "Yêu cầu thanh toán không hợp lệ");
            }
            return gateway.authorize(orderId, amountCents);
        }
    }

    @Mock
    PaymentGateway gateway;

    @Test
    void approvedPaymentReturnsTrue() {
        when(gateway.authorize("ORD-21", 259_900L))
            .thenReturn(true);

        // Test tự tạo đối tượng thật và inject mock.
        PaymentService service = new PaymentService(gateway);

        assertTrue(service.pay("ORD-21", 259_900L));
        verify(gateway).authorize("ORD-21", 259_900L);
    }

    @Test
    void invalidInputDoesNotContactGateway() {
        PaymentService service = new PaymentService(gateway);

        assertThrows(IllegalArgumentException.class,
            () -> service.pay(" ", 259_900L));

        verifyNoInteractions(gateway);
    }
}
~~~

**Vì sao chạy được mà không có Spring?**

- `@ExtendWith(MockitoExtension.class)` khởi tạo trường `@Mock` cho mỗi test và quản lý lifecycle Mockito.
- `PaymentService` được tạo bằng `new`, nhận chính `gateway` mà test đã stub.
- `when(...)` quy định kết quả giả lập; `verify(...)` xác nhận một tương tác nghiệp vụ quan trọng đã xảy ra.
- Test input không hợp lệ không stub gì, vì service phải từ chối **trước** khi chạm vào gateway.
- Không có `@SpringBootTest`, `@Autowired` hay một `ApplicationContext` cần nạp.

Nếu mục tiêu chỉ là **quy tắc validation và việc gọi gateway**, cách này thường nhanh, đơn giản và ít chịu ảnh hưởng khi thay đổi bean configuration.

### `@InjectMocks` có phải Spring injection không?

Không. Mockito cũng có thể dựng `PaymentService` bằng:

~~~java
@Mock
PaymentGateway gateway;

@InjectMocks
PaymentService service;
~~~

Trong một lớp test có `MockitoExtension`, `@InjectMocks` cố tạo hoặc inject mock/spy vào đối tượng được đánh dấu theo khả năng và quy tắc của Mockito. Đây **không phải** Spring `@Autowired`, không đọc toàn bộ Spring bean definitions và không xác minh cấu hình container.

Khi service có constructor rõ ràng, viết `new PaymentService(gateway)` thường minh bạch hơn vì thấy chính xác dependency được truyền. `@InjectMocks` hữu ích trong một số test, nhưng không biến unit test thành Spring context test.

## 5. Spring context test: thay bean thật bằng `@MockitoBean`

Trong ví dụ này, ta cố ý tạo một `ApplicationContext` tối giản:

- Có một bean `PaymentGateway` thật (`OfflinePaymentGateway`), để minh họa **việc thay thế**.
- Có một bean `PaymentService`, được Spring tạo bằng constructor injection.
- Test khai báo `@MockitoBean(enforceOverride = true)` cho `PaymentGateway`.
- Sau khi context được dựng, test dùng `@Autowired PaymentService` và kiểm tra service nhận đúng mock được thay vào context.

### 5.1. Dependency Maven minh họa

Dự án dùng Spring Boot 3.4.x hoặc một bộ Spring Boot/Spring Framework tương thích:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Ví dụ dependency trên **giả định dự án đã dùng Spring Boot parent hoặc BOM để quản lý version**. Không thêm một version Mockito/JUnit khác riêng lẻ khi Spring Boot đang quản lý tập dependency tương thích. Để dùng `@MockitoBean`, cần chắc chắn `spring-test` trong cây phụ thuộc có API này (Spring Framework 6.2+).

### 5.2. File test tự chứa

Tạo `src/test/java/demo/SpringBeanReplacementTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@SpringBootTest(classes = SpringBeanReplacementTest.TestApp.class)
class SpringBeanReplacementTest {

    interface PaymentGateway {
        boolean authorize(String orderId, long amountCents);
    }

    // Implementation thật, không được gọi khi bean đã bị thay.
    static final class OfflinePaymentGateway
            implements PaymentGateway {

        @Override
        public boolean authorize(String orderId, long amountCents) {
            throw new IllegalStateException(
                "Không gọi gateway thật trong context test");
        }
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        boolean pay(String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Yêu cầu thanh toán không hợp lệ");
            }
            return gateway.authorize(orderId, amountCents);
        }
    }

    @SpringBootConfiguration
    @Import(Wiring.class)
    static class TestApp {
        // Root Spring Boot test configuration tối giản.
    }

    @Configuration(proxyBeanMethods = false)
    static class Wiring {

        @Bean
        PaymentGateway paymentGateway() {
            return new OfflinePaymentGateway();
        }

        @Bean
        PaymentService paymentService(PaymentGateway gateway) {
            return new PaymentService(gateway);
        }
    }

    @Autowired
    ApplicationContext applicationContext;

    @Autowired
    PaymentService paymentService;

    @MockitoBean(enforceOverride = true)
    PaymentGateway paymentGateway;

    @Test
    void replacementIsTheBeanActuallyInjectedBySpring() {
        // Bean lấy từ context chính là Mockito mock trên test field.
        assertSame(
            paymentGateway,
            applicationContext.getBean(PaymentGateway.class));

        when(paymentGateway.authorize("ORD-21", 259_900L))
            .thenReturn(true);

        assertTrue(paymentService.pay("ORD-21", 259_900L));
        verify(paymentGateway).authorize("ORD-21", 259_900L);
    }

    @Test
    void gatewayCanRejectPaymentWithoutCallingRealAdapter() {
        when(paymentGateway.authorize("ORD-22", 100_000L))
            .thenReturn(false);

        assertFalse(paymentService.pay("ORD-22", 100_000L));
        verify(paymentGateway).authorize("ORD-22", 100_000L);
    }

    @Test
    void invalidPaymentDoesNotUseReplacementBean() {
        assertThrows(IllegalArgumentException.class,
            () -> paymentService.pay(" ", 100_000L));

        verifyNoInteractions(paymentGateway);
    }
}
~~~

Ở đây `@SpringBootTest` kích hoạt kiểm thử sử dụng Spring context. Lớp `TestApp` và `Wiring` cung cấp chính xác các bean cần cho ví dụ, tránh phải scan cả ứng dụng thật.

Khi Spring tạo `PaymentService`, dependency `PaymentGateway` được giải quyết thành **mock bean** đã thay thế. Vì vậy:

1. `applicationContext.getBean(PaymentGateway.class)` là cùng instance với field `paymentGateway` trên test (kiểm chứng bằng `assertSame`).
2. `paymentService` được **Spring inject** từ `ApplicationContext`, không phải đối tượng test tự tạo.
3. `verify(paymentGateway).authorize(...)` quan sát lời gọi của service vì service đang sử dụng **chính bean thay thế đó**.
4. Phương thức thật `OfflinePaymentGateway.authorize(...)` không chạy khi test gọi service, do bean đã được thay.
5. `@MockitoBean(enforceOverride = true)` yêu cầu tồn tại bean đích để **thay thế**; nếu thiếu bean đích, context setup thất bại thay vì âm thầm tạo thêm một bean.

Không cần thêm `@ExtendWith(MockitoExtension.class)` chỉ để `@MockitoBean` hoạt động. `@SpringBootTest` được tích hợp với Spring TestContext/`SpringExtension`; cơ chế bean override và vòng đời mock ở đây được quản lý bởi Spring Test, không phải chỉ bởi annotation `@Mock` của Mockito.

Chạy ở dự án Maven có cấu hình JUnit Jupiter phù hợp:

~~~powershell
mvn -Dtest=SpringBeanReplacementTest test
~~~

Kết quả kỳ vọng cho file này là **3 tests, 0 failures, 0 errors** khi phiên bản Spring Test hỗ trợ `@MockitoBean` và Spring Boot context được cấu hình như ví dụ. Đây là kết quả dự kiến, không phải thông tin đã chạy Maven trong workspace.

## 6. Vì sao `@Mock` không thể thay thế bean một cách tự động?

Giả sử một test có `@SpringBootTest`, Spring đã tạo `PaymentService` trong context, và ta chỉ thêm:

~~~java
@Mock
PaymentGateway paymentGateway;

@Autowired
PaymentService paymentService;
~~~

Đây **không phải cách thay bean**. Dù `@Mock` được khởi tạo bởi `MockitoExtension` hoặc `openMocks(...)`, nó chỉ là một field ở test. Spring không tự động quyết định dùng field ấy thay bean `PaymentGateway` đã đăng ký trong context.

Tình huống dễ xảy ra:

~~~text
ApplicationContext:
    PaymentGateway thật -------> PaymentService bean

Test instance:
    @Mock PaymentGateway mock (một object riêng)

when(mock.authorize(...)).thenReturn(true)
paymentService.pay(...)
verify(mock).authorize(...) -> Wanted but not invoked
~~~

Trong trường hợp xấu, `paymentService.pay(...)` vẫn gọi gateway thật, khiến test vô tình truy cập môi trường bên ngoài hoặc ném exception. Vì thế, nếu service được lấy bằng `@Autowired` từ context, **không được giả định một field `@Mock` độc lập đã tự động thay dependency của service**.

Cách sửa đúng phụ thuộc vào mục tiêu:

- Nếu chỉ kiểm tra logic service, **bỏ Spring context** và tự tạo `new PaymentService(mock)`.
- Nếu muốn kiểm tra Spring wiring/slice, dùng **`@MockitoBean`** để đăng ký bean thay thế trong context rồi lấy service bằng `@Autowired`.

Tránh sửa bằng cách thêm `@InjectMocks PaymentService service` vào test Spring context mà vẫn `@Autowired` một service khác. Khi đó có thể tồn tại **hai instance PaymentService**, một do Mockito tạo và một do Spring quản lý; test dễ stub/verify nhầm đối tượng.

## 7. `@MockitoBean` thay bean như thế nào?

### Theo kiểu, tên và qualifier

Với **một bean duy nhất** có kiểu `PaymentGateway`, khai báo:

~~~java
@MockitoBean
PaymentGateway paymentGateway;
~~~

thường đủ để Spring Test xác định bean cần thay. Nếu có **nhiều bean cùng kiểu**, cần chỉ rõ bean nào thuộc hợp đồng test, chẳng hạn bằng tên hoặc qualifier phù hợp:

~~~java
@MockitoBean(name = "primaryPaymentGateway")
PaymentGateway primaryPaymentGateway;
~~~

Và nếu cần giữ tính chặt chẽ về cấu hình:

~~~java
@MockitoBean(
    name = "primaryPaymentGateway",
    enforceOverride = true)
PaymentGateway primaryPaymentGateway;
~~~

Các đoạn này minh họa **cú pháp lựa chọn bean**, không phải phần cần bổ sung vào test chính. `name` phải đúng bean name đã đăng ký trong ứng dụng thật.

**Quan trọng:** mặc định `@MockitoBean` có thể áp dụng chiến lược **replace-or-create**: nếu không tìm thấy bean thích hợp để thay, framework có thể tạo mock bean mới. Đây là tính năng hữu ích để cung cấp dependency cho một test context, nhưng cũng có thể **che việc bean mong muốn không được đăng ký**.

Nếu bài test được viết để kiểm chứng **thay đúng một bean vốn phải tồn tại**, dùng `enforceOverride = true` như ví dụ chính. Nếu bài test chỉ cần một collaborator giả cho slice context, việc cho phép tạo bean có thể là mục đích hợp lệ.

### Bean được thay ở thời điểm nào?

Spring TestContext xử lý bean override trong quá trình chuẩn bị context/bean definitions, trước khi các dependency liên quan được inject vào bean service trong cấu hình bình thường. Nhờ đó, `PaymentService` nhận đối tượng thay thế khi Spring dựng bean.

Không cần gọi thủ công `applicationContext.getBeanFactory().registerSingleton(...)` trong từng test để chèn mock. Cách tự sửa bean factory sau khi context đã tạo thường phức tạp và có thể không thay những reference mà service đã giữ sẵn.

### Nếu một bean đã được autowire qua field hoặc qualifier?

Tùy cấu hình, Spring có thể chọn bean dựa trên type, qualifier và tên. Test phải bảo đảm **bean override nhắm đúng bean mà service thật sự inject**. Nếu có nhiều gateway, việc thay nhầm một bean có thể dẫn đến hai hiện tượng:

1. `verify(...)` trên mock không thấy tương tác vì service đang dùng bean khác.
2. Service tiếp tục gọi implementation thật mặc dù test nhìn thấy một field Mockito mock.

Lúc đó, hãy kiểm tra bean definition, qualifier tại injection point và `@MockitoBean(name = ...)`; đừng vội chuyển matcher thành `any()` vì nguyên nhân không nằm ở đối số gọi.

## 8. `@MockBean` trong mã Spring Boot cũ và hướng chuyển đổi

Nhiều codebase Spring Boot trước 3.4 có mẫu:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;

@SpringBootTest
class LegacyPaymentContextTest {

    @MockBean
    PaymentGateway gateway;

    @Autowired
    PaymentService service;
}
~~~

`@MockBean` ở đây là **API Spring Boot Test** để thêm hoặc thay mock bean trong context, không phải `@Mock` thuần. Kể từ Spring Boot 3.4, annotation này được đánh dấu deprecated và ứng dụng tương thích có thể chuyển sang:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class PaymentContextTest {

    @MockitoBean
    PaymentGateway gateway;

    @Autowired
    PaymentService service;
}
~~~

Đây là hai đoạn **minh họa phiên bản**, không phải file chạy độc lập: `PaymentGateway` và `PaymentService` cần được định nghĩa và context cần có cấu hình tương ứng.

**Đừng đổi import một cách máy móc trong mọi dự án.** Spring Framework 6.2+ có cơ chế bean override mới; một số thuộc tính, lựa chọn reset, quy tắc tìm bean hoặc tích hợp mở rộng có khác biệt. Khi nâng cấp, hãy chạy lại test context để kiểm tra thực sự đã thay đúng bean và giữ nguyên các ngữ nghĩa mà test yêu cầu.

Nếu dự án đang dùng Spring Boot đời cũ chưa có `@MockitoBean`, có thể tiếp tục dùng `@MockBean` theo API mà version đó hỗ trợ. Bài học ở đây là **phân biệt mock độc lập với mock được Spring quản lý trong context**, không ép tất cả dự án dùng chung một import bất kể phiên bản.

## 9. `@MockitoBean` không giống `@MockitoSpyBean`

Khi tìm hiểu bean override, cần phân biệt **mock thay thế toàn bộ hành vi** với **spy bọc bean thật**:

| Lựa chọn | Hành vi phương thức chưa stub | Trường hợp nên dùng |
| --- | --- | --- |
| `@Mock` thuần | Mockito trả giá trị mặc định nếu không stub. | Unit test không khởi động Spring. |
| `@MockitoBean` | Bean trong context được thay bằng Mockito mock; lời gọi chưa stub dùng mặc định Mockito. | Cần container nhưng phải cô lập một collaborator. |
| `@MockitoSpyBean` | Bọc bean thật bằng Mockito spy; phương thức chưa stub thường chạy thật. | Cần quan sát/chặn một phần hành vi của bean thật một cách có kiểm soát. |

Với spy của Spring, phương thức thật **có thể ghi database, gọi HTTP hoặc thay đổi trạng thái**, vì đó không phải mock rỗng. Khi cần stub spy, nên cân nhắc họ API `doReturn(...).when(spy).method(...)` để tránh vô tình gọi thật trong lúc cấu hình bằng `when(spy.method())`.

Không dùng `@MockitoSpyBean` chỉ để thay `@MockitoBean` khi muốn bảo đảm test không đụng hạ tầng. Spy có mục đích khác và có thể làm test khó kiểm soát hơn nếu bean thật chứa side effect.

## 10. Lifecycle, reset và chi phí của Spring context

### `@Mock` trong unit test

Với `MockitoExtension` và lifecycle JUnit Jupiter mặc định, mock được quản lý theo mỗi test. Các stub và verification của test A không nên trở thành tiền điều kiện của test B.

### Mock bean trong Spring context test

Spring TestContext có cơ chế **cache ApplicationContext** để tránh khởi tạo lại toàn bộ context cho mỗi test. Vì vậy, đừng suy luận rằng cứ sang test khác thì Spring nạp một context mới. Các tiện ích Mockito bean override có cơ chế quản lý/reset mock giữa các test theo thiết lập được hỗ trợ; với cấu hình mặc định thường có **reset sau mỗi test**.

Một số hệ quả:

- Không dùng lịch sử `verify` từ test trước làm tiền điều kiện test sau.
- Không giữ stubbing trên mock bean với mong muốn nó tự tồn tại qua cả test suite.
- Không lạm dụng `@DirtiesContext` chỉ để “làm sạch Mockito”: nó buộc Spring bỏ cache context, thường tốn thời gian hơn cơ chế reset mock phù hợp.
- Nếu thay bean bằng cấu hình khác nhau giữa các lớp test, Spring có thể tạo **những context cache khác nhau**; một bộ test với nhiều override không cần thiết có thể chậm đáng kể.

### Strict stubbing có giống nhau không?

`MockitoExtension` thường áp dụng strict stubbing cho các mock do nó quản lý. Với bean override của Spring Test, việc khởi tạo/reset mock **được Spring quản lý**, và không nên mặc định rằng các quy tắc strictness, lifecycle và báo lỗi `UnnecessaryStubbingException` giống hệt một unit test chỉ dùng `MockitoExtension`.

Để giảm setup thừa trong cả hai loại test, vẫn nên khai báo:

~~~java
when(gateway.authorize("ORD-21", 259_900L))
    .thenReturn(true);
~~~

**trong đúng test cần nó**, không trong một `@BeforeEach` chung cho cả những test validation không gọi gateway. Đây là cách giữ bài test tự chứa và dễ bảo trì, dù cơ chế strictness cụ thể của hai kiểu test có thể khác.

## 11. Khi nào chọn unit test, slice test hay `@SpringBootTest`?

| Mục tiêu | Thiết lập khuyến nghị | Lý do |
| --- | --- | --- |
| Kiểm tra logic của `PaymentService`, validation, tương tác với gateway | **JUnit + `@Mock` + service thật bằng `new`**. | Nhanh, ít phụ thuộc Spring configuration, lỗi dễ khoanh vùng. |
| Kiểm tra một controller với Spring MVC mapping/validation | **`@WebMvcTest`** và mock bean cho dependency phù hợp. | Nạp phạm vi MVC thay vì toàn bộ ứng dụng. |
| Kiểm tra service được Spring inject đúng bean, qualifier, profile hoặc cấu hình | **Spring context test** với `@MockitoBean` chọn lọc. | Có container thật để kiểm chứng wiring, mock chỉ ở ranh giới cần cô lập. |
| Kiểm tra Spring Security filter, transaction wiring hoặc bean lifecycle phức tạp | Spring test context phù hợp, chỉ thay dependency bên ngoài khi cần. | Một phần hành vi nằm trong container, unit test thuần có thể bỏ sót. |
| Kiểm tra repository/JPA mapping thật | `@DataJpaTest` hoặc integration test với database kiểm thử. | Thay repository bằng mock sẽ không kiểm tra câu truy vấn hay mapping thật. |
| Kiểm tra HTTP/DB/queue adapter thật hoạt động đúng | Integration/contract test, môi trường kiểm thử cô lập. | Mock bean không thực thi adapter thật. |

Ví dụ với MVC slice:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderService orders;

    // Test request/response MVC ở đây.
}
~~~

Đây là **phác thảo cấu trúc**, không phải file test độc lập: cần có `OrderController`, `OrderService`, các import và endpoint tương ứng. Mục tiêu là thấy khi một controller do Spring MVC Test tạo cần dependency, mock bean thay thế có thể cung cấp collaborator đó trong slice context.

**Thực hành tốt:** đừng dùng `@SpringBootTest` cho tất cả test chỉ vì dự án là Spring Boot. Một service thuần với constructor injection thường không cần container để chứng minh logic của nó.

## 12. Chẩn đoán những lỗi hay gặp

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Wanted but not invoked` khi verify một field `@Mock` | Service `@Autowired` đang dùng bean Spring khác, không phải mock trên field. | Dùng unit test tự inject `@Mock` hoặc thay bean bằng `@MockitoBean`. |
| Test gọi HTTP thật dù đã tạo `@Mock Gateway` | Mock chưa được gắn vào object graph của `ApplicationContext`. | Kiểm tra wiring và dùng bean override đúng scope. |
| Context không load sau `@MockitoBean(enforceOverride = true)` | Không tìm được bean thích hợp để override. | Xác định bean definition, type, tên và qualifier; nếu muốn **thêm** bean mới, không dùng enforce override. |
| Test thay nhầm một bean cùng interface | Có nhiều bean `PaymentGateway`, lựa chọn theo type/name chưa rõ. | Dùng `name`/`@Qualifier` đúng bean mà service nhận. |
| Không tìm thấy annotation `@MockitoBean` khi biên dịch | Bộ `spring-test` quá cũ hoặc dependency không đồng bộ. | Kiểm tra Spring Framework version; với Spring Boot cũ dùng API được version ấy hỗ trợ. |
| Test đòi `@MockBean` nhưng nâng cấp Boot có cảnh báo deprecated | API cũ được giữ để tương thích trong giai đoạn chuyển đổi. | Đánh giá chuyển sang `@MockitoBean` và chạy test để bảo vệ semantics. |
| Stubbing biến mất giữa hai test | Mock bean đã được reset theo lifecycle của test. | Mỗi test tự khai báo stubbing cần thiết; không dựa vào test chạy trước. |
| Nhiều test context chậm | Nạp context rộng, nhiều override hoặc cache context không được tái sử dụng. | Ưu tiên unit test/slice, giảm khác biệt cấu hình giữa các lớp test. |
| `@MockitoSpyBean` vô tình gây I/O | Spy còn chạy phương thức thật chưa stub. | Chọn mock thay thế toàn bộ, hoặc cô lập I/O bằng thiết kế rõ ràng. |
| Test xanh nhưng thanh toán thực không chạy | Gateway đã bị mock nên không có HTTP/transaction thật. | Thêm integration/contract test dành cho adapter. |

### Một bài toán khó: bean override có thể che thiếu cấu hình

Giả sử một Spring slice test không có bean `PaymentGateway`. Nếu test viết `@MockitoBean PaymentGateway gateway`, Spring TestContext có thể **thêm mock bean** để thỏa dependency. Test chạy được, nhưng điều đó không chứng minh ứng dụng production có bean `PaymentGateway` trong profile tương ứng.

Đây không nhất thiết là lỗi: ở controller slice, việc cung cấp mock dependency có thể là ý định hoàn toàn hợp lệ. Nhưng nếu test nhằm xác nhận ứng dụng đã cấu hình gateway đúng, phải dùng `enforceOverride = true` khi tương thích và kiểm tra context phù hợp.

**Hỏi trước khi thay bean:** “Test này cần *một collaborator giả để chạy qua nhánh*, hay cần *chứng minh bean thật tồn tại và được nối đúng*?” Hai mục tiêu dẫn đến chiến lược override khác nhau.

## 13. Bài luyện tập và tiêu chí đánh giá

Từ `PaymentServiceUnitTest` và `SpringBeanReplacementTest` ở trên, thử các kịch bản độc lập:

1. **Đo chi phí khái niệm:** liệt kê các thành phần cần để chạy unit test `@Mock` so với context test `@MockitoBean`. Chỉ test thứ hai cần `ApplicationContext` và bean configuration.
2. **Phân biệt instance:** trong context test, giữ `assertSame(paymentGateway, applicationContext.getBean(PaymentGateway.class))`. Giải thích vì sao điều này chứng minh mock thuộc object graph Spring.
3. **Làm sai có chủ ý:** thay field `@MockitoBean` thành `@Mock` và cấu hình Mockito mock riêng trong một test thí nghiệm. Quan sát vì sao `PaymentService` do Spring tạo không nhất thiết dùng mock ấy. Khôi phục ngay cách override đúng.
4. **Kiểm tra input không hợp lệ:** chạy test không stubbing `PaymentGateway` và xác nhận `verifyNoInteractions(...)`. Đừng thêm stub “phòng hờ” không cần thiết.
5. **Phát hiện thiếu bean:** tạm bỏ khai báo `@Bean PaymentGateway paymentGateway()` trong cấu hình test, giữ `@MockitoBean(enforceOverride = true)` và quan sát lỗi tạo context. So sánh với ý nghĩa của replace-or-create.
6. **Nhiều implementation:** giả sử ứng dụng có `primaryPaymentGateway` và `backupPaymentGateway`. Viết cấu hình test chỉ override bean mà service đang inject, tránh nhầm tên và qualifier.
7. **Chọn cấp độ test:** với validation của service, wiring của Spring MVC controller, query JPA và HTTP adapter, quyết định test nào nên dùng `@Mock`, `@MockitoBean`, slice test hoặc integration test thật.

Trước khi kết thúc một test Spring dùng Mockito, kiểm tra:

- Đối tượng đang kiểm thử do **test tự tạo** hay do **Spring inject**?
- Mock được truyền trực tiếp vào constructor, hay là **bean đã được Spring thay**?
- Bean override có chọn đúng type/name/qualifier không?
- Test có đang nạp Spring context chỉ để thực hiện một assertion logic thuần không?
- Có stub thừa, verify quá nhiều tương tác hoặc vô tình gọi implementation thật không?
- Nếu phụ thuộc bị thay bằng mock, đã có test khác kiểm tra adapter/DB/HTTP thật ở cấp phù hợp chưa?

**Tiêu chí hoàn thành:** người học giải thích được vì sao `@Mock` **không tự động thay bean trong `ApplicationContext`**, biết dùng `@MockitoBean` (hoặc `@MockBean` trong dự án dùng API cũ) để thay dependency của service do Spring quản lý, và lựa chọn cấp độ kiểm thử tiết kiệm nhưng vẫn bảo vệ đúng hợp đồng.

**Ghi nhớ:** `@Mock` quản lý **đối tượng giả trong phạm vi test Mockito**; `@MockitoBean` quản lý **mock bean được đưa vào Spring ApplicationContext** để các bean do container tạo nhận dependency thay thế. Khi chỉ cần kiểm thử logic, ưu tiên `@Mock` và constructor injection thủ công. Khi cần kiểm tra wiring hoặc hành vi của Spring context, dùng bean override đúng phạm vi, khai báo stubbing vừa đủ và không coi mock bean là bằng chứng adapter thật đã hoạt động.
