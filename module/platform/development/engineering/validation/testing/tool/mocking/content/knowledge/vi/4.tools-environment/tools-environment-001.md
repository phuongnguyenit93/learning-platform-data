# Hệ sinh thái mocking trên JVM và vai trò của Mockito

Khi kiểm thử Java trên JVM, **mocking** là kỹ thuật thay thế một cộng tác viên của đơn vị đang kiểm thử (*system under test* — SUT) bằng một *test double* có hành vi được kiểm soát. Mockito là thư viện mocking phổ biến trong Java vì có thể tạo double, cấu hình giá trị trả về và xác minh tương tác bằng API ngắn gọn. Tuy nhiên, Mockito chỉ đảm nhiệm **một phần** của môi trường kiểm thử: JUnit hoặc TestNG chạy bài test; các công cụ HTTP, cơ sở dữ liệu và container giúp kiểm thử tích hợp ở những ranh giới khác.

Bài học này đặt Mockito vào đúng vị trí trong hệ sinh thái JVM, hướng dẫn cấu hình thực hành với JUnit 5 và giải thích khi nào nên dùng Mockito, fake tự viết hoặc công cụ kiểm thử tích hợp.

## 1. Một bài test Java dùng nhiều công cụ với vai trò khác nhau

Hãy hình dung `CheckoutService` gọi `PaymentGateway` để thu tiền và `OrderRepository` để lưu kết quả. Mục tiêu của một unit test có thể là: *nếu thanh toán thất bại thì đơn hàng không được lưu*. Ta muốn kiểm thử logic của service mà không kết nối đến hệ thống thanh toán hoặc database.

```mermaid
flowchart TB
    T["JUnit 5 / TestNG<br/>chạy test, assertion, vòng đời"] --> S["CheckoutService<br/>SUT thật"]
    S --> P["PaymentGateway<br/>Mockito stub/mock"]
    S --> R["OrderRepository<br/>Mockito mock hoặc fake"]
    P -. "khi chạy thật" .-> H["HTTP / API thanh toán"]
    R -. "khi chạy thật" .-> D["JDBC / database"]
    I["WireMock / MockWebServer<br/>test adapter HTTP"] -.-> H
    C["Testcontainers / test database<br/>test adapter lưu trữ"] -.-> D
```

Trong sơ đồ, JUnit tổ chức vòng đời của test và cung cấp assertion; Mockito thay cộng tác viên tại **ranh giới trực tiếp** của `CheckoutService`. Khi muốn xác minh adapter HTTP tạo request đúng hoặc repository chạy SQL đúng, ta đổi phạm vi SUT và dùng công cụ kiểm thử tích hợp phù hợp. Mock trả lời theo cấu hình không chứng minh được API hay database thật hoạt động.

| Vai trò | Công cụ / kỹ thuật thường gặp trên JVM | Giải quyết điều gì? |
| --- | --- | --- |
| Chạy test và assertion | JUnit Jupiter (JUnit 5), TestNG, AssertJ, Hamcrest | Tổ chức test, kiểm tra kết quả, báo cáo thất bại. AssertJ/Hamcrest là thư viện assertion, không tạo mock. |
| Tạo test double động | **Mockito**, EasyMock, JMockit | Thay cộng tác viên, stub phản hồi, quan sát hoặc xác minh lời gọi theo API của từng thư viện. |
| Mocking thuận tiện cho Kotlin | MockK; Mockito kết hợp `mockito-kotlin` | Hỗ trợ cú pháp và đặc điểm của Kotlin; lựa chọn tùy dự án. |
| Fake/stub tự viết | Lớp Java `implements` interface, repository trong bộ nhớ, `Clock.fixed(...)` | Mô phỏng hành vi cụ thể mà không cần thư viện mocking. |
| Giả lập dịch vụ ở ranh giới HTTP | WireMock, OkHttp MockWebServer | Nhận request HTTP thật từ client, trả phản hồi kiểm soát được để test adapter. |
| Kiểm thử cùng dịch vụ thật trong môi trường ngắn hạn | Testcontainers và database/message broker thử nghiệm | Chạy thành phần hạ tầng phục vụ integration test; bản chất không phải mock đối tượng Java. |
| Hỗ trợ test trong Spring | Spring Test, Spring Boot Test và tích hợp Mockito | Tạo/kiểm soát application context và thay bean ở test cấp framework khi cần. |

### Vì sao không gọi tất cả là “mock”?

*Test double* là khái niệm bao trùm. **Stub** chủ yếu cung cấp dữ liệu định trước; **fake** có triển khai đơn giản nhưng hoạt động được; **mock** theo cách phân loại dựa trên tương tác sẽ ghi nhận và cho phép xác minh lời gọi; **spy** theo dõi hoặc điều chỉnh một đối tượng thật. Mockito gọi đối tượng do `mock(...)` hay `@Mock` tạo ra là *mock*, nhưng chính đối tượng đó có thể đóng vai **stub** khi ta chỉ dùng `when(...).thenReturn(...)`, hoặc đóng vai **mock tương tác** khi dùng `verify(...)`.

Mockito cũng hỗ trợ `spy(...)` và `@Spy`, nhưng spy có thể chạy mã thật, bao gồm tác dụng ngoài. Chỉ nên dùng khi hành vi thật đó là điều test chủ động cần giữ.

## 2. Vai trò và phạm vi của Mockito

Mockito thao tác trực tiếp với các đối tượng Java được truyền cho SUT. Những khả năng cơ bản gồm:

1. **Tạo mock:** `Mockito.mock(MyPort.class)` hoặc khai báo `@Mock MyPort port`.
2. **Stubbing:** `when(port.find("A")).thenReturn(value)` để kiểm soát phản hồi, hoặc `thenThrow(...)` để tạo lỗi có chủ đích.
3. **Argument matcher:** `eq(...)`, `any(...)`, `argThat(...)` để khớp tham số khi stub hay verify. Khi dùng matcher trong một lời gọi Mockito, mọi đối số của lời gọi đó cũng phải được biểu diễn bằng matcher.
4. **Verification:** `verify(port).save(...)`, `never()`, `times(n)` để xác minh tương tác mang ý nghĩa nghiệp vụ.
5. **ArgumentCaptor:** thu thập đối số thực được gửi đến cộng tác viên rồi kiểm tra các thuộc tính cần bảo đảm.
6. **Hỗ trợ JUnit Jupiter:** `MockitoExtension` tạo và quản lý các field `@Mock` theo vòng đời của bài test, đồng thời hỗ trợ kiểm tra stubbing không hợp lý.

Mockito có thể tạo mock của nhiều class và interface mà không yêu cầu bạn tự viết `implements`. Cơ chế hỗ trợ mock class `final`, một số static method hoặc constructor phụ thuộc phiên bản, *mock maker* và khả năng instrument bytecode của JVM. Các khả năng này không nên trở thành thiết kế mặc định: nếu service nhận một interface qua constructor, việc mock tại interface thường dễ hiểu và ít phụ thuộc chi tiết triển khai hơn.

**Giới hạn chính:** Mockito không chạy SQL thay database, không gửi request HTTP thay client, không kiểm tra chính xác cấu hình Spring và không bảo đảm hợp đồng với một dịch vụ thật. Nó chỉ mô phỏng các lời gọi trong JVM theo kịch bản test thiết lập.

## 3. Chuẩn bị môi trường Java, JUnit Jupiter và Mockito

Ví dụ thực hành dưới đây dùng **Java 17+, JUnit Jupiter (JUnit 5) và Mockito**. Một dự án Gradle dùng Kotlin DSL có thể cấu hình như sau:

```kotlin
// build.gradle.kts — phiên bản minh họa, có thể căn chỉnh với BOM/version catalog của dự án
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.12.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter:5.18.0")
}

tasks.test {
    useJUnitPlatform()
}
```

Các phiên bản là **ví dụ cấu hình**, không phải khẳng định bản mới nhất. Khi áp dụng vào dự án, dùng phiên bản đã được quản lý và kiểm tra tương thích với JDK/build tool hiện có. `mockito-junit-jupiter` cung cấp `MockitoExtension` và phụ thuộc Mockito cần thiết; nếu không dùng extension, dự án có thể chỉ cần `mockito-core` cho API mocking cơ bản.

Với Maven, nhóm dependency test tương ứng là:

```xml
<!-- Trích trong phần <dependencies> của pom.xml;
     khai báo các property phiên bản trong cấu hình Maven của dự án. -->
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>${mockito.version}</version>
    <scope>test</scope>
</dependency>
```

Maven còn cần test runner hỗ trợ JUnit Platform (chẳng hạn Maven Surefire tương thích); nhiều dự án dùng parent/BOM đã cấu hình sẵn. Với Gradle, `useJUnitPlatform()` là điểm cần kiểm tra khi JUnit Jupiter test không được phát hiện. Các lệnh thông dụng là `./gradlew test` (Linux/macOS), `gradlew.bat test` (Windows) hoặc `mvn test` (Maven) trong dự án tương ứng.

### `@Mock` được khởi tạo bằng cách nào?

Với JUnit Jupiter:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock PaymentGateway paymentGateway;
}
```

Nếu quên `@ExtendWith(MockitoExtension.class)` và không khởi tạo các annotation theo cách khác, field `@Mock` có thể vẫn là `null`. Cũng có thể tạo mock trực tiếp bằng `Mockito.mock(PaymentGateway.class)` mà không cần extension. Khi dùng `MockitoAnnotations.openMocks(this)`, cần đóng `AutoCloseable` trả về sau bài test, đặc biệt với những cấu hình có quản lý tài nguyên. Không trộn nhiều cơ chế khởi tạo mock chỉ để giải quyết cùng một field.

JUnit 4 dùng runner/rule khác với JUnit Jupiter; ví dụ trong bài này sử dụng **JUnit Jupiter** nên không áp dụng cú pháp JUnit 4 một cách máy móc.

## 4. Ví dụ unit test: Mockito làm việc với JUnit 5

Định nghĩa một cổng thanh toán và cổng ghi nhận kết quả. Ví dụ chia các kiểu thành file Java phù hợp trong dự án (mỗi `public` top-level type đặt trong file cùng tên; các kiểu package-private có thể nằm cùng package):

```java
// Các kiểu minh họa trong cùng package
record Order(String id, long amountCents) {}

record PaymentResult(boolean approved, String transactionId) {}

record PaymentAudit(String orderId, String transactionId) {}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountCents);
}

interface AuditRepository {
    void save(PaymentAudit audit);
}

final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final AuditRepository auditRepository;

    CheckoutService(PaymentGateway paymentGateway,
                    AuditRepository auditRepository) {
        this.paymentGateway = paymentGateway;
        this.auditRepository = auditRepository;
    }

    boolean checkout(Order order) {
        PaymentResult result = paymentGateway.charge(
            order.id(), order.amountCents()
        );

        if (!result.approved()) {
            return false;
        }

        auditRepository.save(
            new PaymentAudit(order.id(), result.transactionId())
        );
        return true;
    }
}
```

`CheckoutService` là SUT thật. Cả hai cổng là phụ thuộc trực tiếp; HTTP client và database ở phía sau triển khai production của chúng là phụ thuộc gián tiếp. Test truyền mock qua constructor để cô lập các tác động ngoài.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway paymentGateway;
    @Mock AuditRepository auditRepository;

    @Test
    void thanhToanThanhCongThiLuuBanGhiDung() {
        Order order = new Order("order-42", 150_000L);
        when(paymentGateway.charge(eq("order-42"), eq(150_000L)))
            .thenReturn(new PaymentResult(true, "tx-99"));

        boolean accepted = new CheckoutService(
            paymentGateway, auditRepository
        ).checkout(order);

        assertTrue(accepted);
        ArgumentCaptor<PaymentAudit> auditCaptor =
            ArgumentCaptor.forClass(PaymentAudit.class);
        verify(auditRepository).save(auditCaptor.capture());
        assertEquals(new PaymentAudit("order-42", "tx-99"),
                     auditCaptor.getValue());
    }

    @Test
    void thanhToanThatBaiThiKhongLuuBanGhi() {
        Order order = new Order("order-43", 80_000L);
        when(paymentGateway.charge("order-43", 80_000L))
            .thenReturn(new PaymentResult(false, null));

        boolean accepted = new CheckoutService(
            paymentGateway, auditRepository
        ).checkout(order);

        assertFalse(accepted);
        verifyNoInteractions(auditRepository);
    }
}
```

Phân tích các vai trò:

- **JUnit Jupiter:** `@Test` định nghĩa bài test; `assertTrue`, `assertFalse`, `assertEquals` kiểm tra đầu ra và dữ liệu quan sát được.
- **MockitoExtension:** khởi tạo hai mock từ `@Mock` trước mỗi bài test và hỗ trợ vòng đời tích hợp JUnit Jupiter.
- **Stubbing:** `when(...).thenReturn(...)` cho phép chọn rõ nhánh thanh toán thành công/thất bại. Không cần mạng hoặc cấu hình gateway thật.
- **Argument matcher:** `eq(...)` thể hiện điều kiện khớp đối số. Ở ví dụ thành công, cả hai đối số của cùng lời gọi dùng matcher, đúng quy tắc của Mockito.
- **Verification và captor:** `verify(auditRepository).save(...)` xác nhận có lệnh ghi audit khi thanh toán thành công; `ArgumentCaptor` kiểm tra chính xác dữ liệu được gửi đi. Với mặc định Mockito, lời gọi verify không kèm `times(...)` yêu cầu một lời gọi khớp.
- **Tương tác không được phép:** `verifyNoInteractions(auditRepository)` thể hiện quy tắc nghiệp vụ rằng thanh toán thất bại không được lưu audit.

Test xác nhận phản ứng của service đối với kết quả gateway. Nó **không** xác nhận REST request của gateway, SQL của repository hoặc giao dịch thật. Những thành phần này có thể được kiểm thử riêng bằng integration/contract test.

## 5. Vì sao các công cụ khác vẫn cần thiết?

### Kiểm tra HTTP client: WireMock hoặc MockWebServer

Nếu SUT chuyển thành `HttpPaymentGateway`, việc mock chính interface `PaymentGateway` sẽ bỏ qua toàn bộ mã HTTP cần kiểm tra. Khi đó, một HTTP server chạy trong quá trình test có thể trả `200`, `400`, `500` hay body lỗi theo kịch bản, đồng thời ghi lại request. WireMock hỗ trợ quy tắc stub request/response, còn MockWebServer thuận tiện cho việc xếp phản hồi và kiểm tra request ở mức giao thức.

Ví dụ, muốn chứng minh adapter gửi đúng header, method và JSON, cần để HTTP client chạy thật đến server thử nghiệm. Mockito mock của `PaymentGateway` không chứa bằng chứng này.

### Kiểm tra database: fake khác với database thật

`InMemoryOrderRepository` tự viết có thể lưu các `Order` vào `Map` và hỗ trợ service test chạy nhanh. Nhưng fake không tự kiểm tra SQL, migration, unique constraint hay transaction. Với repository JDBC/JPA, integration test cùng database phù hợp — có thể được cung cấp bởi Testcontainers — mới xác nhận các đặc tính đó.

### Kiểm tra Spring context: mock tại bean boundary

Trong unit test thuần, thường chỉ cần `new CheckoutService(mockGateway, mockRepository)`; không cần tạo Spring context. Với test thực sự cần chạy Spring, framework có cơ chế thay bean bằng mock trong context. Ví dụ Spring Framework mới có `@MockitoBean` (trong `spring-test`); `@MockBean` thuộc các phiên bản Spring Boot trước và đã được đánh dấu deprecated ở những phiên bản Boot mới. **Chọn annotation theo phiên bản Spring của dự án**, tránh áp dụng lẫn lộn.

Spring test có chi phí dựng context lớn hơn unit test thuần. Chỉ bật context khi chính cấu hình bean, wiring hoặc hành vi framework là điều cần xác minh.

### Dự án Kotlin: API và đặc thù ngôn ngữ

Kotlin có class `final` theo mặc định, null-safety, hàm extension và coroutine. Có thể dùng Mockito cùng `mockito-kotlin` để có API thân thiện hơn với Kotlin, hoặc chọn MockK khi phù hợp với quy ước của đội. Đừng giả định rằng ví dụ Java với `when(...)` có thể chép nguyên xi vào Kotlin: `when` là từ khóa Kotlin và API idiomatic cũng khác.

## 6. Lưu ý khi làm việc với JVM và mock maker

Mockito sử dụng cơ chế tạo mock/instrument bytecode, nên một số khả năng phụ thuộc vào phiên bản Mockito, JDK và mock maker đang hoạt động. Các dự án dùng Mockito hiện đại có thể mock nhiều class `final`; nhưng mock static hoặc constructor là công cụ đặc biệt và cần được giới hạn phạm vi.

Ví dụ khi bắt buộc phải mock static method:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticExampleTest {
    @Test
    void chiMockStaticTrongPhamViCanThiet() {
        try (MockedStatic<LegacyIdGenerator> ids =
                 mockStatic(LegacyIdGenerator.class)) {
            ids.when(LegacyIdGenerator::nextId).thenReturn("test-id");

            assertEquals("test-id", LegacyIdGenerator.nextId());
        }
    }
}

final class LegacyIdGenerator {
    static String nextId() {
        return java.util.UUID.randomUUID().toString();
    }
}
```

`MockedStatic` phải được đóng, nên `try-with-resources` giúp tránh để cấu hình static mock rò sang các thao tác khác. Trong code mới, một interface `IdGenerator` hoặc `Supplier<String>` truyền qua constructor thường là ranh giới dễ kiểm thử hơn. Một số môi trường JDK mới hạn chế hoặc cảnh báo về dynamic agent attachment; nếu Mockito báo lỗi instrument/mock maker, hãy kiểm tra tổ hợp Mockito–JDK, cấu hình test JVM và hướng dẫn chính thức theo phiên bản đang sử dụng trước khi thay đổi cờ JVM. Không nên sao chép ngẫu nhiên các cấu hình `-javaagent` hoặc giải pháp cũ giữa các dự án.

Spy cũng cần thận trọng: `when(spy.realMethod())` có thể gọi phương thức thật ngay lúc cấu hình. Nếu cần stub phương thức trên spy, dạng `doReturn(value).when(spy).realMethod()` thường an toàn hơn đối với tác dụng ngoài khi thiết lập stub, nhưng các lời gọi khác lên spy vẫn có thể chạy code thật.

## 7. Dấu hiệu môi trường đang cấu hình sai

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra hợp lý |
| --- | --- | --- |
| `@Mock` vẫn `null` | Chưa bật `MockitoExtension` hoặc chưa khởi tạo annotation | Kiểm tra `@ExtendWith(MockitoExtension.class)` với JUnit Jupiter; hoặc tạo mock tường minh. |
| Test JUnit Jupiter không được chạy | Thiếu JUnit Platform integration/engine hoặc cấu hình runner | Kiểm tra `useJUnitPlatform()` trong Gradle, Surefire trong Maven và dependency test. |
| `InvalidUseOfMatchersException` | Trộn đối số literal với matcher trong cùng lời gọi Mockito | Dùng `eq(literal)` cho đối số còn lại, hoặc bỏ matcher nếu không cần. |
| Báo `UnnecessaryStubbingException` | Đã stub lời gọi mà kịch bản test không sử dụng ở chế độ strict stubbing | Xóa stub thừa; chỉ dùng `lenient` khi có lý do rõ ràng. |
| Mock class/static thất bại | Mock maker hoặc cơ chế JVM instrumentation không hỗ trợ trong môi trường hiện tại | Kiểm tra phiên bản, JDK, cấu hình mock maker/agent và log lỗi. |
| Test pass dù adapter HTTP/SQL lỗi | Đã thay adapter bằng Mockito nên mã adapter thật không chạy | Thêm test chuyên cho adapter ở ranh giới HTTP/database. |
| Test gãy sau khi refactor dù kết quả đúng | Verify số lần, thứ tự hoặc method nội bộ quá chi tiết | Ưu tiên assertion trên đầu ra và tác động nghiệp vụ, giảm tương tác không cần thiết. |

Một thói quen có ích là viết test trước tiên bằng dữ liệu thật đơn giản và assertion trên kết quả. Khi cần kiểm soát phụ thuộc I/O hoặc kiểm tra tương tác bắt buộc, mới thêm mock và stub tương ứng. Cách đó hạn chế các mock dư thừa làm test khó đọc.

## 8. Chọn công cụ theo điều muốn chứng minh

| Câu hỏi kiểm thử | Ranh giới phù hợp | Lựa chọn gợi ý |
| --- | --- | --- |
| Service có từ chối thanh toán thất bại và không lưu audit? | Unit test của `CheckoutService` | JUnit 5 + Mockito tại `PaymentGateway` và `AuditRepository`. |
| Cần một repository đơn giản cho nhiều test nghiệp vụ? | Unit test với trạng thái trong bộ nhớ | Fake tự viết; mock không bắt buộc. |
| HTTP adapter có tạo đúng request và xử lý status/body lỗi? | Test `HttpPaymentGateway` với HTTP client thật | WireMock hoặc MockWebServer. |
| Repository có ánh xạ dữ liệu và xử lý transaction đúng? | Integration test của repository | Test database phù hợp; có thể dùng Testcontainers. |
| Cấu hình dependency injection của Spring có nối các bean đúng? | Spring context test | Spring Test và cơ chế thay bean khi cần. |
| Kotlin coroutine service cần stub suspend function? | Unit test Kotlin | Cân nhắc MockK hoặc Mockito với API Kotlin phù hợp. |

### Bài tập thực hành

Một `NotificationService` nhận `TemplateRenderer` thuần và `EmailSender` gọi SMTP. Hãy chọn công cụ cho ba yêu cầu:

1. Kiểm tra service không gọi gửi email khi địa chỉ nhận rỗng.
2. Kiểm tra adapter SMTP chuyển đúng tên người nhận và nội dung email theo giao thức mà ứng dụng sử dụng.
3. Kiểm tra một chuỗi đăng ký – gửi email – lưu lịch sử hoạt động đúng với cơ sở dữ liệu thực trong môi trường test.

**Gợi ý:** (1) JUnit Jupiter với `TemplateRenderer` thật nếu thuần, `EmailSender` mock và `verifyNoInteractions` cho nhánh bị từ chối; (2) test adapter qua SMTP test server phù hợp, vì mock interface không kiểm chứng giao thức; (3) integration test với các adapter và hạ tầng thử nghiệm tương ứng, trong đó database có thể chạy bằng Testcontainers. Không cần dùng Mockito ở mọi ranh giới.

**Nguyên tắc ghi nhớ:** JUnit/TestNG trả lời “bài test chạy và khẳng định điều gì?”; Mockito trả lời “cộng tác viên Java nào cần được thay thế, phản hồi gì và tương tác nào cần bảo đảm?”; công cụ HTTP và môi trường tích hợp trả lời “adapter có hoạt động đúng khi giao tiếp với hạ tầng hay không?”. Chọn đúng mức kiểm thử và mức cô lập giúp bài test vừa nhanh, vừa có ý nghĩa, vừa ít vỡ khi refactor.
