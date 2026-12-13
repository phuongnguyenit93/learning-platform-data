# @MockBean, @SpyBean và cơ chế thay bean theo phiên bản Spring

Mockito có thể tạo một mock bằng `mock(PaymentGateway.class)` hoặc `@Mock` mà **không cần Spring**. Nhưng trong một bài test sử dụng Spring `ApplicationContext`, service thật thường được Spring tạo và inject các dependency theo bean. Nếu test muốn thay `PaymentGateway` trong context bằng mock, một field `@Mock` đơn thuần **không tự thay bean** mà Spring đã inject cho service.

Vì vậy, Spring cung cấp cơ chế **bean override trong test**. Tên annotation thay đổi theo phiên bản: nhiều dự án Spring Boot 3.x có `@MockBean` và `@SpyBean`, còn dự án sử dụng Spring Framework 6.2+ có `@MockitoBean` và `@MockitoSpyBean`. Trong Spring Boot 4.0, hai annotation cũ của Spring Boot đã bị loại bỏ.

Bài này giải thích chính xác **thứ gì được thay**, **thay vào thời điểm nào**, **spy khác mock ra sao**, và **khi nào không nên khởi động Spring context chỉ để dùng Mockito**. Mục tiêu là viết test Java dễ đọc, không gửi request thật, có assertion nghiệp vụ và ít bị vỡ khi refactor.

> Quy tắc cốt lõi: **`@Mock` tạo một test double trong lớp test; `@MockitoBean`/`@MockBean` can thiệp vào bean trong Spring test context.** Hai nhóm annotation không thể thay cho nhau chỉ bằng đổi import.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `@Mock`/`@Spy` của Mockito với các annotation mock/spy **bean của Spring**.
2. Chọn annotation đúng cho Spring Boot 3.3 trở về trước, Spring Boot 3.4–3.5 và Spring Boot 4.x.
3. Dùng `@MockitoBean` để thay một bean thật bằng mock trong `ApplicationContext` của test.
4. Dùng `@MockitoSpyBean` để bọc một **bean thật đã tồn tại** bằng spy; stub bằng `doReturn(...).when(spy)...` khi cần.
5. Hiểu `REPLACE_OR_CREATE`, `REPLACE` với `enforceOverride = true` và `WRAP`; chọn đúng semantics.
6. Tránh lỗi do nhiều bean cùng kiểu, thiếu bean, tên field/qualifier, context caching, AOP proxy và bean scope.
7. Viết một bài test Spring TestContext bằng JUnit Jupiter + Mockito, bên cạnh một bài unit test Mockito không tải Spring.
8. Lập kế hoạch chuyển `@MockBean`/`@SpyBean` sang API mới mà không đổi mù quáng toàn bộ annotation.

## 2. Ba mức kiểm thử: không phải test nào cũng cần Spring

| Mức kiểm thử | Tạo đối tượng đang kiểm thử | Thay dependency | Dùng khi |
| --- | --- | --- | --- |
| Unit test thuần Mockito | `new Service(mock)` | `@Mock`, `mock(...)` | Kiểm tra logic và tương tác, cần nhanh và cô lập |
| Spring slice/component test | Spring tạo một phần bean/context | `@MockitoBean` hoặc `@MockBean` theo phiên bản | Kiểm tra DI, controller, MVC slice hoặc một cụm bean |
| Spring integration test | Spring tạo context lớn hơn, có thể kèm hạ tầng test | Mock có chọn lọc hoặc adapter thật | Kiểm tra wiring, cấu hình, transaction, HTTP/persistence |

Một bài test thuần Mockito thông thường:

```java
@ExtendWith(MockitoExtension.class)
class MembershipServiceUnitTest {
    @Mock MemberGateway members;
    @Mock WelcomePort welcomes;

    @Test
    void taoThanhVienVaGuiThongBao() {
        MembershipService service =
                new MembershipService(members, welcomes);
        when(members.create("lan@example.test")).thenReturn("M-42");

        MembershipReceipt result = service.register("lan@example.test");

        assertEquals(
                new MembershipReceipt("M-42", "lan@example.test"),
                result);
        verify(welcomes).send("lan@example.test", "M-42");
    }
}
```

Đoạn này dùng các kiểu `MemberGateway`, `WelcomePort`, `MembershipService` và `MembershipReceipt` được định nghĩa đầy đủ ở mục 6. Nó yêu cầu static imports `when`, `verify`, `assertEquals` và các annotation của JUnit/Mockito. **Không có `@SpringBootTest` và không có Spring context**. Khi không cần kiểm tra bean wiring, đây thường là lựa chọn đơn giản nhất.

Nếu SUT được lấy từ Spring context:

```java
@Autowired MembershipService service;
@Mock MemberGateway members;
```

thì `members` không tự động thay cho bean mà `service` đã nhận qua Spring DI. Muốn thay bean **trong context**, phải dùng cơ chế override của Spring hoặc tự cấu hình context một cách rõ ràng.

## 3. Bảng tương thích theo phiên bản Spring

| Nền tảng | Annotation mock bean | Annotation spy bean | Ghi chú |
| --- | --- | --- | --- |
| Spring Boot 3.3 và các dòng Boot cũ hỗ trợ API này | `@MockBean` | `@SpyBean` | Cung cấp bởi Spring Boot Test |
| Spring Boot 3.4–3.5 / Spring Framework 6.2+ | **Ưu tiên** `@MockitoBean` | **Ưu tiên** `@MockitoSpyBean` | Annotation cũ bị deprecated từ Boot 3.4 |
| Spring Boot 4.x / Spring Framework 7.x | `@MockitoBean` | `@MockitoSpyBean` | `@MockBean` và `@SpyBean` của Boot **đã bị loại bỏ** |
| Spring Framework 6.2+ không dùng Spring Boot | `@MockitoBean` | `@MockitoSpyBean` | Hỗ trợ bởi Spring TestContext framework |

**Hai nhóm có package import khác nhau:**

```java
// API cũ của Spring Boot, không còn trong Boot 4.0:
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;

// API mới của Spring Framework (từ 6.2):
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

// Mockito thuần; KHÔNG phải Spring bean override:
import org.mockito.Mock;
import org.mockito.Spy;
```

Đoạn import trên là **bảng đối chiếu**, không có ý yêu cầu import tất cả trong cùng một test. Khi xây dựng bài test, chọn đúng nhóm theo phiên bản framework.

**Lưu ý:** Cơ chế mới không giống cơ chế cũ ở mọi thuộc tính. Ví dụ vị trí hỗ trợ annotation, việc tạo bean khi chưa có, proxy và cơ chế tìm ứng viên có những điểm cần kiểm tra khi nâng cấp. Không chuyển toàn bộ source bằng cách tìm-thay tên mà không chạy test context.

## 4. Điều gì diễn ra khi Spring thay một bean trong test?

Spring TestContext cần biết bean nào sẽ được tạo hoặc thay **trước khi context hoàn tất khởi tạo và inject dependency**. Một bean override được áp dụng trong quá trình chuẩn bị context cho test, để SUT do Spring tạo có thể nhận mock/spy thích hợp.

```mermaid
flowchart TD
    T["JUnit chạy Spring TestContext"] --> C["Đọc @ContextConfiguration / @SpringBootTest"]
    C --> O["Phân tích @MockitoBean / @MockitoSpyBean"]
    O --> B{"Chiến lược override?"}
    B -- "REPLACE_OR_CREATE hoặc REPLACE" --> M["Đăng ký mock thay bean đích"]
    B -- "WRAP" --> S["Lấy bean thật, bọc bằng spy"]
    M --> I["Spring inject dependency vào SUT"]
    S --> I
    I --> X["JUnit chạy test; when/doReturn, assert, verify"]
```

Ví dụ cụ thể: service `MembershipService` có constructor nhận `MemberGateway`. Nếu test dùng `@MockitoBean MemberGateway members` đúng target, đối tượng `MembershipService` được Spring lấy từ context sẽ nhận **mock bean**, không nhận adapter thật mà production thường dùng.

Ngược lại, nếu test chỉ khai báo `@Mock MemberGateway members`, Mockito tạo một mock trong fixture nhưng Spring **không tự cập nhật** bean `MemberGateway` bên trong context.

### Thay bean không có nghĩa thay mọi đối tượng cùng kiểu

- Chỉ bean được Spring quản lý và được chọn bởi cơ chế override bị ảnh hưởng.
- Một object do code gọi `new MemberGatewayImpl()` ngoài Spring không bị thay.
- Một bean được tạo ở **context khác** không mặc nhiên nhận cùng mock.
- Static method, constructor gọi trực tiếp và resource tạo ngoài Spring không tự biến thành Mockito mock.

Vì thế hãy xác định **đúng ranh giới injection** trước khi chọn annotation.

## 5. So sánh @Mock, @MockBean, @MockitoBean, @SpyBean, @MockitoSpyBean

| Annotation | Thuộc thư viện | Ảnh hưởng Spring context? | Chạy method thật mặc định? |
| --- | --- | --- | --- |
| `@Mock` | Mockito | **Không** | Không; mặc định Mockito |
| `@Spy` | Mockito | **Không tự động** | Có, trừ lời gọi đã stub |
| `@MockBean` | Spring Boot Test cũ | **Có**, mock một bean | Không |
| `@SpyBean` | Spring Boot Test cũ | **Có**, spy một bean | Có |
| `@MockitoBean` | Spring Framework Test | **Có**, mock bean bằng override | Không |
| `@MockitoSpyBean` | Spring Framework Test | **Có**, bọc bean thật thành spy | Có |

**`@InjectMocks` cũng không phải annotation thay Spring bean.** Nó là cơ chế Mockito cố lắp mock/spy vào một object đích trong test fixture; không điều khiển Spring `ApplicationContext`, không thay `@Autowired` và không tương đương dependency injection đầy đủ của Spring.

Tóm lại, hãy dùng `@Mock` cho **unit test thuần**; chỉ dùng bean override khi bạn **thực sự kiểm thử context của Spring**.

## 6. Ví dụ xuyên suốt Java 17: đăng ký thành viên

Ta dùng service thật nhận hai collaborator: một cổng lưu thành viên và một cổng gửi thông báo. Logic kiểm tra email vẫn chạy thật trong mọi test.

### 6.1. Các kiểu nghiệp vụ

```java
record MembershipReceipt(String memberId, String email) {}

interface MemberGateway {
    String create(String email);
}

interface WelcomePort {
    void send(String email, String memberId);
}

final class MembershipService {
    private final MemberGateway members;
    private final WelcomePort welcomes;

    MembershipService(MemberGateway members, WelcomePort welcomes) {
        this.members = java.util.Objects.requireNonNull(members);
        this.welcomes = java.util.Objects.requireNonNull(welcomes);
    }

    MembershipReceipt register(String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email không hợp lệ");
        }

        String memberId = members.create(email);
        if (memberId == null || memberId.isBlank()) {
            throw new IllegalStateException("Không tạo được mã thành viên");
        }

        welcomes.send(email, memberId);
        return new MembershipReceipt(memberId, email);
    }
}
```

Ba yêu cầu quan trọng:

1. Dữ liệu sai → ném `IllegalArgumentException` **trước khi gọi các port**.
2. Tạo thành công → trả đúng receipt và **gửi thông báo đến đúng email với ID vừa tạo**.
3. Cổng tạo mã lỗi/rỗng → không gửi thông báo thành công.

Từ đây ta sẽ thay **bean** thay vì chỉ tạo mock trong một field bất kỳ.

### 6.2. Cấu hình Spring cho test

Ví dụ `@Configuration` dưới đây tạo ba bean. Hai adapter mặc định sẽ ném lỗi nếu bị gọi, nhờ đó chúng ta dễ nhận ra test chưa thay đúng bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MembershipTestConfig {
    @Bean
    MemberGateway memberGateway() {
        return email -> {
            throw new IllegalStateException("Không gọi gateway thật trong test");
        };
    }

    @Bean
    WelcomePort welcomePort() {
        return (email, id) -> {
            throw new IllegalStateException("Không gửi thông báo thật trong test");
        };
    }

    @Bean
    MembershipService membershipService(
            MemberGateway members, WelcomePort welcomes) {
        return new MembershipService(members, welcomes);
    }
}
```

Trong dự án thật, config này có thể được đặt ở test source set hoặc thay bằng production configuration theo phạm vi bạn muốn kiểm tra. Tên `MembershipTestConfig` chỉ minh họa; các port giả ném lỗi, không có network hoặc database.

## 7. @MockitoBean: test Spring context với hai bean được thay

Ví dụ sau chạy với **Spring Framework 6.2+** và JUnit Jupiter qua `@SpringJUnitConfig`, không phụ thuộc vào Spring Boot để giải thích annotation:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(MembershipTestConfig.class)
class MembershipSpringContextTest {
    @Autowired MembershipService service;
    @Autowired ApplicationContext context;

    @MockitoBean(enforceOverride = true) MemberGateway members;
    @MockitoBean(enforceOverride = true) WelcomePort welcomes;

    @Test
    void contextDaThayDungBean() {
        assertSame(members, context.getBean(MemberGateway.class));
        assertSame(welcomes, context.getBean(WelcomePort.class));
    }

    @Test
    void dangKyThanhCongQuaServiceDuocSpringInject() {
        when(members.create("lan@example.test")).thenReturn("M-42");

        MembershipReceipt result = service.register("lan@example.test");

        assertEquals(
                new MembershipReceipt("M-42", "lan@example.test"),
                result);
        verify(members).create("lan@example.test");
        verify(welcomes).send("lan@example.test", "M-42");
    }

    @Test
    void emailRongKhongGoiBatKyPortNao() {
        assertThrows(IllegalArgumentException.class,
                () -> service.register("  "));

        verifyNoInteractions(members, welcomes);
    }

    @Test
    void gatewayTraIdRongKhongGuiWelcome() {
        when(members.create("lan@example.test")).thenReturn("");

        assertThrows(IllegalStateException.class,
                () -> service.register("lan@example.test"));

        verifyNoInteractions(welcomes);
    }
}
```

**Điều được kiểm thử ở đây:** Spring tạo `MembershipService` với hai collaborator đã được override, và code thật của `MembershipService.register(...)` chạy với phản hồi do Mockito cung cấp. `@MockitoBean(enforceOverride = true)` bảo đảm phải có bean ứng viên để thay; nếu config không có `MemberGateway` hoặc `WelcomePort` tương ứng, context chuẩn bị cho test sẽ thất bại thay vì tự thêm bean mới.

**Không cần `@ExtendWith(MockitoExtension.class)` chỉ để `@MockitoBean` hoạt động.** `@SpringJUnitConfig` đã tích hợp SpringExtension và cơ chế bean override thuộc Spring TestContext. MockitoExtension là công cụ khác, phù hợp với field `@Mock` trong các unit test không cần context.

Với Spring Boot, có thể thay `@SpringJUnitConfig(...)` bằng một cấu hình test như `@SpringBootTest(classes = ...)`, khi đó cần chọn scope context thích hợp. Đừng tải toàn bộ ứng dụng chỉ để kiểm tra một phép tính thuần có thể test bằng `new Service(mock)`.

## 8. @MockBean của Spring Boot 3.x: cú pháp cũ

Trên Spring Boot 3.3 trở về trước, và các dự án Boot 3.4–3.5 chưa migration, test có thể dùng:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;

@SpringBootTest(classes = MembershipTestConfig.class)
class LegacyMembershipBootTest {
    @Autowired MembershipService service;

    @MockBean MemberGateway members;
    @MockBean WelcomePort welcomes;

    @Test
    void register() {
        when(members.create("lan@example.test")).thenReturn("M-42");

        assertEquals("M-42",
                service.register("lan@example.test").memberId());
        verify(welcomes).send("lan@example.test", "M-42");
    }
}
```

Đoạn trên giả định import JUnit và các static imports giống mục 7. `@MockBean` là **API của Spring Boot**, không phải API trực tiếp của Mockito; nó thêm hoặc thay bean trong Boot test context tùy cấu hình.

**Quan trọng về phiên bản:**

- Trong Spring Boot **3.4**, `@MockBean` và `@SpyBean` đã bị đánh dấu deprecated để chuyển sang Spring Framework annotations.
- Trong Spring Boot **4.0**, các annotation Boot cũ này **không còn**; import cũ sẽ không compile.
- Với dự án còn ở Boot 3.3, `@MockitoBean` của Spring Framework 6.2 có thể **chưa tồn tại**, nên không được chỉ đổi import nếu chưa nâng nền tảng tương thích.

Đừng nhầm thông báo deprecation với lỗi Mockito: trên Boot 3.4–3.5, code cũ có thể vẫn chạy nhưng cần lên kế hoạch migration trước khi nâng Boot 4.

## 9. @SpyBean và @MockitoSpyBean: giữ method thật

**Mock bean:** mặc định không chạy implementation thật, cho phép test chủ động stub phản hồi.

**Spy bean:** bọc một **bean có implementation thật**, mặc định gọi method thật; test có thể thay một số lời gọi và verify tương tác. Cách này có thể hữu ích khi muốn giữ một phần hành vi, nhưng cũng dễ khiến test phụ thuộc chi tiết triển khai.

Ví dụ:

```java
class FeePolicy {
    long baseFee() {
        return 10_000L;
    }

    long total(int packages) {
        if (packages <= 0) {
            throw new IllegalArgumentException("Số kiện phải dương");
        }
        return baseFee() + 1_000L * packages;
    }
}
```

Với Spring TestContext API mới:

```java
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.verify;

@SpringJUnitConfig(FeePolicySpyTest.Config.class)
class FeePolicySpyTest {
    @Configuration(proxyBeanMethods = false)
    static class Config {
        @Bean FeePolicy feePolicy() {
            return new FeePolicy();
        }
    }

    @MockitoSpyBean FeePolicy feePolicy;

    @Test
    void chayMethodThatKhiKhongStub() {
        assertEquals(12_000L, feePolicy.total(2));
    }

    @Test
    void ghiDeMotMethodNhungGiuPhanConLaiChayThat() {
        doReturn(20_000L).when(feePolicy).baseFee();

        assertEquals(22_000L, feePolicy.total(2));
        verify(feePolicy).baseFee();
    }
}
```

**Vì sao dùng `doReturn`?** Trên spy, `when(spy.method()).thenReturn(...)` có thể **gọi method thật ngay trong giai đoạn Arrange**, gây I/O, thay state hoặc ném exception. `doReturn(...).when(spy)...` giúp tránh việc chạy method khi đang khai báo stubbing.

### Legacy @SpyBean

Ở dự án Spring Boot 3.x còn dùng API cũ:

```java
import org.springframework.boot.test.mock.mockito.SpyBean;

// Trong lớp test Spring Boot 3.x có bean FeePolicy tồn tại:
@SpyBean FeePolicy feePolicy;
```

Khi chuyển lên Spring Boot 4.x, dùng `@MockitoSpyBean` của Spring Framework và kiểm tra lại semantics bọc bean, AOP proxy và lựa chọn ứng viên — không chỉ đổi tên annotation.

## 10. Phân biệt REPLACE_OR_CREATE, REPLACE và WRAP

Spring Framework TestContext định nghĩa các **chiến lược override** mà `@MockitoBean` và `@MockitoSpyBean` sử dụng:

| Khai báo | Chiến lược | Khi bean đích không tồn tại | Ý nghĩa |
| --- | --- | --- | --- |
| `@MockitoBean` | `REPLACE_OR_CREATE` | **Tạo một mock bean mới** | Thay một bean hoặc bổ sung mock nếu thiếu |
| `@MockitoBean(enforceOverride = true)` | `REPLACE` | **Thất bại** | Chỉ chấp nhận thay bean thật đã tồn tại |
| `@MockitoSpyBean` | `WRAP` | **Thất bại** | Phải có đúng một bean ứng viên để bọc |

Điều này ảnh hưởng đáng kể tới độ tin cậy của test.

Giả sử một module cấu hình đã vô tình bỏ bean `PaymentGateway`. Test có `@MockitoBean PaymentGateway payments` mặc định vẫn có thể tạo một bean mới và khiến Spring context khởi động. Nếu mục tiêu là kiểm tra rằng bean production **phải có mặt** và được thay, nên dùng:

```java
@MockitoBean(enforceOverride = true)
PaymentGateway payments;
```

Tất nhiên `PaymentGateway` phải là kiểu đã khai báo trong ứng dụng tương ứng; đây là snippet độc lập minh họa cú pháp, không thuộc `MembershipService` ở trên.

**Đừng kết luận mọi trường hợp `REPLACE_OR_CREATE` đều sai:** trong slice test, có thể bạn chủ động không load adapter thật và muốn một mock bean mới để đáp ứng injection. Quan trọng là hiểu test có đang **thay bean đã có** hay **tạo một bean còn thiếu**.

## 11. Có nhiều bean cùng kiểu: name và @Qualifier

Ví dụ context có hai cổng gửi mail:

```java
interface MailPort {
    void send(String recipient);
}

@Configuration(proxyBeanMethods = false)
class MailConfig {
    @Bean("primaryMail")
    MailPort primaryMail() {
        return recipient -> { };
    }

    @Bean("backupMail")
    MailPort backupMail() {
        return recipient -> { };
    }
}
```

Khi đó:

```java
@MockitoBean MailPort mail;
```

có thể mơ hồ vì tồn tại nhiều bean ứng viên. Cần chỉ định:

```java
@MockitoBean(name = "primaryMail", enforceOverride = true)
MailPort primaryMail;
```

hoặc dùng qualifier trong trường hợp phù hợp:

```java
@MockitoBean
@Qualifier("primaryMail")
MailPort mail;
```

Ở đây `MailPort` là interface minh họa, hai implementation no-op chỉ nhằm biểu diễn **hai bean cùng kiểu**; không phải mã gửi email production. Tên `primaryMail`/`backupMail` là **bean name**, không phải nhất thiết là class name. Đoạn mã cần import `@Configuration` và `@Bean` từ `org.springframework.context.annotation` như phần cấu hình ở mục 6.

**Cơ chế tìm ứng viên trong Spring Framework mới:**

1. Field annotation chỉ ra **type** cần mock/spy.
2. Có nhiều bean cùng type → Spring có thể dùng `@Qualifier`.
3. Nếu không có qualifier tường minh, **tên field** có thể là fallback qualifier.
4. `name`/`value` trong annotation có thể nêu **bean name** trực tiếp.

Không nên dựa vào field name tình cờ nếu có nhiều cùng type. Với bean quan trọng, hãy chọn qualifier/name rõ ràng để người đọc biết chính xác bean nào đã bị thay.

## 12. Context caching: cùng một mock type chưa chắc tái dùng cùng context

Spring TestContext có **context cache** để tái sử dụng những context có cấu hình tương đương giữa các lớp test. Điều này giúp giảm thời gian khởi động.

Tuy nhiên, **bean override là một phần của cấu hình context**. Hai test class có cấu hình khác nhau có thể khiến Spring phải tạo các context riêng. Đặc biệt, trong cơ chế `@MockitoBean`/`@MockitoSpyBean`, qualifier và **tên field fallback** có thể ảnh hưởng đến khóa context cache.

Ví dụ:

```java
// Test A
@MockitoBean PaymentGateway paymentGateway;

// Test B
@MockitoBean PaymentGateway payments;
```

Ngay cả khi hai field cùng type, sự khác nhau về tên có thể ảnh hưởng context cache trong một số cấu hình. Hãy **dùng tên field và qualifier nhất quán** giữa các test class thay cùng một bean.

Những nguyên tắc hữu ích:

- Giữ cách khai báo override nhất quán giữa các test có chung context.
- Không lạm dụng `@DirtiesContext`; nó làm context bị loại khỏi cache và có thể khiến suite chạy chậm.
- Tránh mỗi lớp test tạo một danh sách mock bean dài và khác nhau khi chỉ cần unit test thuần.
- Phân biệt **tái sử dụng context** với **tái sử dụng lịch sử stubbing/verification**. Spring có cơ chế reset mock phù hợp giữa các test theo cấu hình; không dựa vào state mock của test trước.

Một lớp test nên có **dữ liệu và stubbing riêng theo kịch bản**, kể cả khi Spring tái sử dụng context. Nếu test chỉ xanh khi chạy theo thứ tự nhất định, đó là vấn đề cô lập test cần sửa.

## 13. @MockitoSpyBean với Spring AOP proxy và @Transactional

Khi bean thật có `@Transactional`, `@Cacheable` hoặc `@Retryable`, Spring có thể tạo **AOP proxy** quanh bean. Cơ chế thay mock và bọc spy **không giống nhau**:

- `@MockitoBean` thay bean bằng **mock thuần**, bỏ qua một số quá trình post-processing của bean gốc; mock thay thế không phải AOP proxy của bean thật.
- `@MockitoSpyBean` bọc instance bean thật thành spy; nếu bean gốc có Spring AOP proxy thì proxy vẫn có thể xuất hiện **bên ngoài spy**.
- Khi test verify/stub spy qua một tham chiếu được proxy, kết quả có thể phụ thuộc cấu trúc proxy/target. Hãy đọc tài liệu `@MockitoSpyBean` và dùng đối tượng đích phù hợp với phiên bản và loại proxy nếu cần.

**Hệ quả quan trọng:** một bài test `@MockitoBean` **không chứng minh** advice transaction/cache/retry của bean đã bị thay vẫn hoạt động. Nó chỉ kiểm tra các bean khác phối hợp đúng với một collaborator giả. Nếu cần chứng minh `@Transactional` tạo transaction thật hoặc `@Cacheable` làm việc, hãy dùng test tích hợp với bean thật và môi trường phù hợp.

Với spy, **self-invocation** giữa các method có thể không đi qua proxy theo cách bạn hình dung. Đừng dùng một chuỗi `verify(spy)...` nội bộ để tuyên bố Spring AOP đã thực sự áp dụng. Kiểm tra hiệu ứng quan sát được và transaction boundary ở tầng test thích hợp.

## 14. Scope, FactoryBean và giới hạn của spy

Cơ chế bean override không chỉ thay giá trị field; nó có thể thay **vòng đời bean**.

Trong cơ chế Spring Framework hiện đại:

- Một bean non-singleton (ví dụ `prototype`) khi bị thay bởi `@MockitoBean` có thể trở thành **singleton mock** trong test.
- Việc bọc bean non-singleton bằng `@MockitoSpyBean` cũng có thể làm định nghĩa bean được xử lý theo singleton trong phạm vi test.
- Với bean do `FactoryBean` tạo, override mock/spy được áp dụng tới **object product do FactoryBean tạo**, không đơn giản là spy chính đối tượng factory.
- Một số scoped proxy không thể được `@MockitoSpyBean` bọc theo cách thông thường.

Do đó, một test dùng mock bean **không chứng minh vòng đời request/prototype của bean thật**. Nếu bài toán quan tâm tới scope, tạo instance mới per-request hoặc AOP proxy, cần test riêng với bean thật.

Đặc biệt với spy, phải có **đúng một bean ứng viên** để bọc. Một bean thiếu hoặc nhiều ứng viên cùng kiểu chưa được phân giải có thể khiến chuẩn bị context thất bại.

## 15. Spring Boot slice test và full context: nên chọn mức nhỏ nhất

Spring Boot có những slice test chỉ tải một phần ứng dụng, ví dụ MVC/controller slice. Trong những bài test này, service phụ thuộc của controller thường **không được tải như production bean đầy đủ**, nên có thể phải bổ sung một mock bean ở ranh giới:

```java
// Sơ đồ ý tưởng: import của @WebMvcTest thay đổi theo dòng Boot.
@WebMvcTest(MembershipController.class)
class MembershipControllerWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean MembershipService service;

    @Test
    void registerReturnsCreated() throws Exception {
        // Stub service, gọi mvc.perform(...), assert response.
    }
}
```

Đoạn này là **khung minh họa**, chưa đủ source để compile vì không định nghĩa controller hoặc setup request. Dùng `@MockitoBean` khi Spring Framework/Boot version hỗ trợ; ở Boot cũ, cú pháp tương ứng là `@MockBean`.

**Chú ý chuyển phiên bản Spring Boot 4:** không chỉ annotation Mockito bean thay đổi; một số annotation/auto-configuration test của Spring Boot cũng chuyển package/module. Khi viết slice test, hãy tra import **đúng Boot version của dự án**, không sao chép nguyên import từ bài viết cho Boot 3.x vào Boot 4.

Quy tắc chọn:

| Muốn chứng minh điều gì? | Test phù hợp |
| --- | --- |
| Service tự xử lý đúng input/output? | Unit test thuần Mockito |
| Controller ánh xạ HTTP status/body đúng? | MVC slice, mock service bean |
| Spring inject bean, qualifier, conditional config đúng? | Spring TestContext/component test |
| Transaction, repository, SQL, migration thật hoạt động? | Integration test với adapter/database phù hợp |
| Spy một bean thật để quan sát tác dụng phụ có chọn lọc? | Context test với `@MockitoSpyBean`, cân nhắc proxy |

Không cần `@SpringBootTest` cho từng service trong dự án. Context quá lớn khiến test chậm, phức tạp và dễ bị ảnh hưởng bởi cấu hình/hạ tầng ngoài phạm vi cần kiểm chứng.

## 16. Di trú @MockBean/@SpyBean sang annotation mới

Khi nâng từ Boot 3.x lên dòng hỗ trợ Spring Framework bean override và nhất là Boot 4.x, quy trình an toàn:

1. **Xác định chính xác phiên bản Spring Boot và Spring Framework**; không suy ra từ cú pháp của một bài test cũ.
2. **Đổi import** từ `org.springframework.boot.test.mock.mockito` sang `org.springframework.test.context.bean.override.mockito`.
3. Với field đơn giản, chuyển `@MockBean` → `@MockitoBean` và `@SpyBean` → `@MockitoSpyBean`; chạy lại test để kiểm chứng.
4. Nếu annotation cũ đặt trong `@Configuration`/`@TestConfiguration`, **không giữ nguyên vị trí đó**. Chuyển sang field hoặc type-level annotation trên **test class**, superclass/interface dùng chung, hoặc custom composed annotation phù hợp phiên bản mới.
5. Kiểm tra bean missing: nếu mục đích **thay bean phải tồn tại**, cân nhắc `@MockitoBean(enforceOverride = true)`.
6. Nếu nhiều bean cùng kiểu, khai báo `@Qualifier` hoặc `name` rõ ràng; giữ tên field ổn định để context cache hiệu quả.
7. Xem các test dùng spy có AOP proxy, `FactoryBean`, scope đặc biệt và side effect thật.
8. Chạy suite theo từng slice và full context; sửa mismatch ở nguồn cấu hình thay vì bật override rộng để mọi test xanh.

### Trước và sau: trường hợp field đơn giản

```java
// Spring Boot 3.x:
@MockBean MemberGateway members;
@SpyBean FeePolicy feePolicy;

// Spring Framework 6.2+ / Spring Boot mới:
@MockitoBean MemberGateway members;
@MockitoSpyBean FeePolicy feePolicy;
```

Đây là **đối chiếu hai phiên bản**, không đặt cả bốn field trong cùng test. Cần đảm bảo `FeePolicy` có một bean thật duy nhất trước khi dùng spy.

### Trước và sau: dùng @TestConfiguration để tập hợp mock

Trong Boot cũ, một `@TestConfiguration` có thể chứa nhiều field `@MockBean`. Với API mới, cách đó **không được hỗ trợ**; nên khai báo override ở cấp test class:

```java
// Ví dụ trên test class dùng Spring Framework 6.2+:
@MockitoBean(types = {MemberGateway.class, WelcomePort.class})
@SpringJUnitConfig(MembershipTestConfig.class)
class MembershipGroupOverrideTest {
    @Autowired MembershipService service;

    @Test
    void contextLoads() {
        assertNotNull(service);
    }
}
```

`@MockitoBean(types = {...})` ở cấp class là một lựa chọn để chia sẻ nhiều mock bean, không cung cấp field trực tiếp để stub. Nếu test cần stub/verify, có thể lấy bean từ `ApplicationContext` hoặc khai báo field annotation trên test. Đoạn trên cần `assertNotNull` của JUnit. Custom composed annotation cũng là lựa chọn cho bộ override dùng lại giữa nhiều lớp test.

**Không thay cơ học các thuộc tính legacy** như `classes`/`value` mà không kiểm tra schema của `@MockitoBean` mới: API và cách tìm bean không hoàn toàn giống nhau.

## 17. Lifecycle mock và sự khác biệt với @Mock thuần

Trong unit test thuần:

```java
@ExtendWith(MockitoExtension.class)
class UnitTest {
    @Mock MemberGateway members;
}
```

MockitoExtension quản lý mock của test class. Không có Spring ApplicationContext để thay đổi.

Trong Spring context test:

```java
@SpringJUnitConfig(MembershipTestConfig.class)
class ContextTest {
    @MockitoBean MemberGateway members;
}
```

Spring TestContext quản lý bean override và vòng đời phù hợp của mock trong context. Mockito vẫn cung cấp cơ chế stubbing/verification, nhưng việc **đăng ký và chọn bean** thuộc Spring.

Spring Boot 4 còn loại bỏ một số listener cũ từng giúp xử lý các annotation Mockito thuần trong Spring test. Nếu field `@Mock` hoặc `@Captor` của bạn không được khởi tạo trong context test sau nâng cấp, hãy dùng **`MockitoExtension` khi thực sự cần các annotation Mockito thuần**, hoặc tạo mock rõ ràng ở test method. Đừng nhầm đây với cơ chế `@MockitoBean`, vốn xử lý bean override qua Spring.

Một số cấu hình còn reset mock được Spring quản lý sau test. Dù cách reset cụ thể tùy phiên bản và cấu hình, **đừng viết test phụ thuộc vào lịch sử tương tác hoặc stub của test trước**, và đừng gọi `Mockito.reset(...)` vô tội vạ trong teardown.

## 18. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Service `@Autowired` vẫn gọi adapter thật | Test dùng `@Mock`, không có bean override | Dùng `@MockitoBean` / `@MockBean` phù hợp phiên bản |
| `Cannot resolve symbol MockBean` khi nâng Boot 4 | API cũ đã bị loại bỏ | Chuyển sang `@MockitoBean` của Spring Framework |
| `Cannot resolve symbol MockitoBean` trên Boot cũ | Spring Framework chưa có annotation mới | Dùng API phù hợp nền tảng hoặc nâng version tương thích |
| Test khởi động được dù bean production bị thiếu | `@MockitoBean` mặc định `REPLACE_OR_CREATE` | Dùng `enforceOverride = true` nếu cần bắt buộc bean tồn tại |
| `@MockitoSpyBean` báo không tìm thấy bean | WRAP yêu cầu bean thật, không tạo mới | Import/cấu hình bean, kiểm tra scope và qualifier |
| `NoUniqueBeanDefinitionException` hoặc override nhầm target | Nhiều bean cùng kiểu; thiếu qualifier/name | Chỉ rõ `name`/`@Qualifier`, kiểm tra wiring |
| Suite tạo rất nhiều context | Field name/qualifier và override config thiếu nhất quán | Chuẩn hóa tên field, giảm context variants, ưu tiên unit test thuần |
| Spy thực thi HTTP thật khi stubbing | `when(spy.call()).thenReturn(...)` gọi method thật | Dùng `doReturn(...)` hoặc mock bean nếu không cần real logic |
| `NotAMockException` khi verify một bean proxy | Tham chiếu thực tế là AOP proxy, không phải trực tiếp Mockito spy | Xem proxy/target; xác minh behavior, dùng API Spring Test phù hợp |
| Test mock bean không kiểm được `@Transactional` | Mock thay thế bypass AOP của bean thật | Viết integration test với real bean và transaction |
| Test chỉ xanh khi chạy riêng | State/context cache, shared fixture, reset/parallel test | Cô lập stubbing mỗi test, không chia sẻ state mutable |
| @MockBean đặt trong @TestConfiguration không chạy sau migration | API mới không hỗ trợ placement này | Chuyển override lên test class/type-level |
| Có bean cùng tên nhưng context khác vẫn gọi thật | Bean override áp dụng đúng **một test context** | Kiểm tra context hierarchy, bean owner và cấu hình test |

Nếu test fail khi khởi tạo context, hãy đọc **root cause** trước khi đổi annotation: lỗi có thể do `NoSuchBeanDefinitionException`, bean name, multiple candidates, scope hoặc cấu hình context chứ không phải Mockito không tạo được mock.

## 19. Checklist lựa chọn đúng phiên bản và phạm vi

Trước khi thêm một mock bean, tự trả lời:

1. **Tôi có cần Spring context không?** Nếu không, dùng `@Mock` và khởi tạo SUT thật qua constructor.
2. **Dự án chạy Spring Boot nào?** Boot 3.3 trở về trước dùng API Boot cũ; Boot 3.4–3.5 nên migration; Boot 4 dùng Spring Framework annotations mới.
3. **Bean đích có tồn tại không?** `@MockitoBean` có thể tạo khi thiếu; `@MockitoSpyBean` yêu cầu có đúng một bean.
4. **Có nhiều bean cùng type không?** Dùng `name`/`@Qualifier` để chọn đúng.
5. **Có thật sự cần method chạy thật không?** Nếu không, mock thay vì spy.
6. **Bean có transaction/cache/AOP hoặc scope đặc biệt không?** Test với spy/mock có thể không giữ nguyên semantics production.
7. **Có đang làm suite chậm vì quá nhiều context?** Cân nhắc slice hẹp hoặc pure unit test; nhất quán tên mock field/qualifier.
8. **Kết quả nghiệp vụ đã được assert chưa?** `verify(...)` một lời gọi đơn lẻ chưa chứng minh SUT xử lý đúng đầu ra.

Một test tốt diễn đạt **đúng hợp đồng Spring đang kiểm tra**, thay vì chỉ bật một annotation cho mọi service.

## 20. Bài tập thực hành

### Bài A — Chọn annotation đúng

Với ba bài test sau, chọn annotation và giải thích lý do:

1. `DeliveryFeeService` được tạo bằng `new DeliveryFeeService(gateway)` trong JUnit 5; chỉ cần giả lập phí vận chuyển.
2. `PaymentController` được lấy bằng Spring MVC slice; cần thay bean `PaymentService` bằng mock.
3. `TaxPolicy` là bean thật trong Spring context; muốn chạy method thật, nhưng stub một phép tra cứu phụ cho test.

**Gợi ý:** lần lượt cân nhắc `@Mock`, `@MockitoBean` và `@MockitoSpyBean` trên nền tảng Spring hỗ trợ API mới. Với Boot legacy, dùng tên annotation cũ tương ứng.

### Bài B — Đăng ký thành viên

Dựa trên `MembershipService` ở mục 6:

1. Viết một test thuần Mockito với `@ExtendWith(MockitoExtension.class)`, hai `@Mock` và SUT thật.
2. Viết một test Spring TestContext với `@SpringJUnitConfig` và hai `@MockitoBean(enforceOverride = true)`.
3. Thử bỏ bean `WelcomePort` khỏi test config. Test context với `enforceOverride = true` phải báo lỗi phù hợp; giải thích vì sao `@MockitoBean` mặc định có thể che thiếu bean.
4. Thêm một bean `WelcomePort` thứ hai; dùng `@Qualifier` hoặc `name` để xác định đúng bean cần thay.
5. Đo thời gian chạy 10 test thuần và 10 context test ở cùng điều kiện; giải thích vì sao cần giới hạn số context.

### Bài C — Spy và AOP

1. Tạo `FeePolicy` thật dưới Spring `@Bean`, dùng `@MockitoSpyBean`.
2. Stub `baseFee()` bằng `doReturn(...)`, assert `total(...)`.
3. Thử `when(spy.baseFee()).thenReturn(...)` trên một method có side effect giả định; giải thích rủi ro.
4. Nếu bean được bọc bởi `@Transactional`/`@Cacheable`, lý giải vì sao một lần `verify(...)` không đủ chứng minh behavior của advice.

### Bài D — Nâng version Spring

Một dự án Spring Boot 3.4 có 25 test `@MockBean`, 3 test `@SpyBean` và một `@TestConfiguration` chứa nhiều `@MockBean`.

1. Lập danh sách test dùng **field annotation** và test dùng **annotation trong configuration**.
2. Chuyển field sang `@MockitoBean`/`@MockitoSpyBean`, cập nhật imports.
3. Thay các annotation trong `@TestConfiguration` bằng annotation trên test class hoặc composed annotation.
4. Kiểm tra các test spy có bean thật duy nhất; kiểm tra các field có cùng type nhưng tên/qualifier khác nhau.
5. Chạy lại suite và so sánh số context được tạo, cảnh báo về cache hoặc missing bean.

### Câu hỏi tự kiểm tra

- Tại sao `@Mock` không tự động thay bean mà Spring đã inject?
- Vì sao `@MockitoBean(enforceOverride = true)` hữu ích khi kiểm tra wiring?
- `@MockitoSpyBean` có tự tạo bean mới nếu không có ứng viên không?
- Khi nào `@MockBean`/`@SpyBean` không còn compile?
- Vì sao đổi tên field `payments` thành `paymentGateway` có thể ảnh hưởng context cache?
- Bean mock có giữ nguyên semantics của `@Transactional` trên bean gốc không?

## 21. Tài liệu chính thức để đối chiếu

- [Spring Framework — @MockitoBean và @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): semantics override, qualifier, AOP và scope.
- [Spring Framework — Bean Overriding in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html): mô hình override trong Spring TestContext.
- [Spring Boot 3.4 — Javadoc @MockBean](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html): đánh dấu deprecated để chuyển sang API của Spring Framework.
- [Spring Boot 3.4 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.4-Release-Notes): cảnh báo khác biệt giữa API cũ và mới.
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): thông tin loại bỏ `@MockBean`/`@SpyBean` và chuyển mock configuration khỏi `@Configuration`.

Các phiên bản ví dụ ở đây phản ánh **mốc thay đổi đã được công bố**. Khi triển khai, luôn đối chiếu phiên bản cụ thể trong build của dự án trước khi chọn imports và thuộc tính annotation.

## 22. Tổng kết

**`@MockBean` và `@SpyBean` là API cũ của Spring Boot để thay hoặc spy bean trong test context.** Chúng bị deprecated từ Spring Boot 3.4 và bị loại bỏ ở Boot 4.0; cơ chế hiện đại sử dụng **`@MockitoBean` và `@MockitoSpyBean`** của Spring Framework.

Điều quan trọng hơn việc đổi tên là **đúng semantics**: `@MockitoBean` mặc định thay hoặc tạo bean; `enforceOverride = true` yêu cầu bean đích tồn tại; `@MockitoSpyBean` bọc một bean thật duy nhất. Qualifier, bean name, AOP proxy, scope và context cache đều có thể ảnh hưởng kết quả test.

Hãy **ưu tiên unit test thuần Mockito** cho logic service, chỉ tải Spring context khi cần kiểm tra wiring hoặc một slice, và không dùng spy/mock thay thế cho test behavior của hạ tầng thật. Dù dùng annotation nào, test cần chạy code nghiệp vụ thật, assert kết quả và verify những tương tác có ý nghĩa — đó là cách giữ bộ test đáng tin cậy khi nâng Spring và refactor ứng dụng.
