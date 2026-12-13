# Tái sử dụng cấu hình tối thiểu mà không che khuất ý nghĩa test

## 1. Tái sử dụng là để giảm lặp, không phải giấu kịch bản

Khi một module có nhiều unit test dùng cùng SUT, repository mock và email gateway mock, ta thường muốn gom phần chuẩn bị chung vào một chỗ. Nếu không cẩn thận, `@BeforeEach` có thể trở thành nơi tạo hàng loạt stub, fixture mặc định và điều kiện ngầm mà mỗi test không thật sự cần.

Kết quả là test method nhìn rất ngắn nhưng khó hiểu:

```java
@BeforeEach
void setUp() {
    when(repository.findById("C-100"))
            .thenReturn(Optional.of(defaultCustomer));
    when(repository.findById("C-404"))
            .thenReturn(Optional.empty());
    when(repository.findById("C-INACTIVE"))
            .thenReturn(Optional.of(inactiveCustomer));
    when(flags.enabled("welcome-email")).thenReturn(true);
    when(clock.instant()).thenReturn(FIXED_TIME);
    service = new CustomerWelcomeService(repository, sender, flags, clock);
}
```

Một test chỉ kiểm tra input trống có thể không sử dụng bất kỳ stub nào ở trên. Với strict stubbing, test còn có thể thất bại do cấu hình dư. Người đọc cũng phải tìm trong setup để biết vì sao một test nhận được dữ liệu nhất định.

**Mục tiêu của bài:** tái sử dụng những phần ổn định và lặp lại — như factory tạo dữ liệu hợp lệ, builder cho object phức tạp, hoặc helper có tên diễn đạt rõ hành vi — trong khi giữ phần quan trọng của kịch bản ngay trong test method.

Trong module **Thực hành sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java**, cách làm này giúp test dễ đọc, phát hiện lỗi stubbing tốt và ít phụ thuộc vào chi tiết nội bộ khi refactor.

## 2. Ba thứ cần phân biệt: fixture, mock và stubbing

| Thành phần | Nó tạo hoặc mô tả điều gì? | Ví dụ |
| --- | --- | --- |
| **Fixture / test data** | Dữ liệu miền hợp lệ mà test dùng làm đầu vào hoặc expected | Một `Customer` đang hoạt động |
| **Mock** | Một collaborator giả để SUT tương tác với nó | `@Mock CustomerRepository repository` |
| **Stubbing** | Hành vi phản hồi của mock cho lời gọi cụ thể | `when(repository.findById("C-100")).thenReturn(...)` |

Một factory tạo `Customer` không cần biết Mockito. Ngược lại, helper `givenCustomerExists(customer)` có thể dùng Mockito để cấu hình repository. Giữ hai trách nhiệm này tách biệt giúp fixture có thể được tái sử dụng trong test thuần, test service hoặc test khác mà không kéo theo mock state.

### 2.1. Fixture factory / Object Mother

Fixture factory (đôi khi gọi là *Object Mother*) cung cấp những object mẫu đã hợp lệ theo invariant của domain. Tên factory nên nói rõ trạng thái quan trọng:

- `anActiveCustomer()` — khách hàng có thể nhận email.
- `anInactiveCustomer()` — khách hàng không được gửi email.
- `aCustomer(id, email, active)` — trường hợp cần chỉ định đầy đủ dữ liệu.

Những tên này diễn đạt ý định tốt hơn `createDefault()` hoặc `getCustomer1()`.

### 2.2. Helper stubbing có tên theo Given

Một helper như `givenCustomerExists(customer)` có thể gom một dòng stubbing lặp lại. Tên hàm phải nói rõ **nó thiết lập hành vi mock**, không phải chỉ tạo object:

```java
private void givenCustomerExists(Customer customer) {
    when(repository.findById(customer.id()))
            .thenReturn(Optional.of(customer));
}
```

Nếu test có một stub đặc biệt hoặc cần nhấn mạnh đối số, viết `when(...)` ngay trong test có thể rõ hơn. Không cần bọc mọi dòng Mockito vào helper chỉ để giảm vài ký tự.

## 3. Một quy tắc đơn giản cho `@BeforeEach`

Với Mockito và JUnit Jupiter, phần setup chung thường chỉ nên:

1. Khởi tạo SUT bằng những mock đã được tạo cho lượt test hiện tại.
2. Tạo các đối tượng hỗ trợ bất biến, thật sự dùng chung trong mọi test.
3. Thiết lập fixture mặc định chỉ khi **mọi test** đều cần đúng hành vi đó và việc mặc định không làm mất thông tin của từng kịch bản.

Ví dụ:

```java
@ExtendWith(MockitoExtension.class)
class CustomerWelcomeServiceTest {
    @Mock CustomerRepository repository;
    @Mock WelcomeEmailSender sender;

    private CustomerWelcomeService service;

    @BeforeEach
    void setUp() {
        service = new CustomerWelcomeService(repository, sender);
    }
}
```

`@BeforeEach` không stub repository hoặc sender. Vì vậy, từng test tự mô tả dữ liệu gián tiếp mà nó cần.

Với JUnit Jupiter mặc định `PER_METHOD`, mỗi lượt test có một test instance mới; MockitoExtension quản lý mock theo vòng đời của lượt đó. Nếu dự án chuyển sang `@TestInstance(PER_CLASS)`, hãy xem lại mutable field và trạng thái dùng chung vì test instance được tái sử dụng.

## 4. Ví dụ Java: dịch vụ gửi email chào mừng

Ta dùng một tình huống nhỏ để minh họa cách tái sử dụng fixture mà vẫn giữ rõ ý nghĩa test.

Quy tắc giả định:

- `customerId` phải khác `null` và không được blank.
- Nếu repository không tìm thấy khách hàng, trả `false` và không gửi email.
- Nếu khách hàng không hoạt động, trả `false` và không gửi email.
- Nếu khách hàng đang hoạt động, gửi email tới đúng địa chỉ và trả `true`.
- Lỗi từ repository hoặc email gateway không bị âm thầm bỏ qua trong ví dụ này.

### 4.1. Domain object

Đặt `Customer.java` trong `src/main/java/com/example/customer/`:

```java
package com.example.customer;

public record Customer(String id, String email, boolean active) {
    public Customer {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("email is required");
        }
    }
}
```

### 4.2. Collaborator interfaces

`CustomerRepository.java`:

```java
package com.example.customer;

import java.util.Optional;

public interface CustomerRepository {
    Optional<Customer> findById(String customerId);
}
```

`WelcomeEmailSender.java`:

```java
package com.example.customer;

public interface WelcomeEmailSender {
    void sendWelcome(String email);
}
```

Hai interface là ranh giới phụ thuộc của service. Unit test không cần database hoặc SMTP server; Mockito sẽ cung cấp phản hồi repository và cho phép xác minh email được gửi đúng địa chỉ.

### 4.3. SUT chạy logic thật

`CustomerWelcomeService.java`:

```java
package com.example.customer;

import java.util.Objects;
import java.util.Optional;

public final class CustomerWelcomeService {
    private final CustomerRepository repository;
    private final WelcomeEmailSender sender;

    public CustomerWelcomeService(
            CustomerRepository repository,
            WelcomeEmailSender sender) {
        this.repository = Objects.requireNonNull(repository);
        this.sender = Objects.requireNonNull(sender);
    }

    public boolean sendWelcome(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }

        Optional<Customer> customer = repository.findById(customerId);
        if (customer.isEmpty() || !customer.get().active()) {
            return false;
        }

        sender.sendWelcome(customer.get().email());
        return true;
    }
}
```

Service không biết Mockito. Nó chỉ dùng interface và thực hiện quy tắc nghiệp vụ.

## 5. Tạo fixture dùng lại nhưng giữ dữ liệu rõ nghĩa

Tạo `CustomerFixtures.java` trong `src/test/java/com/example/customer/`:

```java
package com.example.customer;

final class CustomerFixtures {
    private CustomerFixtures() {}

    static Customer anActiveCustomer() {
        return aCustomer("C-100", "lan@example.test", true);
    }

    static Customer anInactiveCustomer() {
        return aCustomer("C-200", "minh@example.test", false);
    }

    static Customer aCustomer(
            String id, String email, boolean active) {
        return new Customer(id, email, active);
    }
}
```

Factory trả về một object mới mỗi lần được gọi. Dữ liệu mặc định hợp lệ và tên method nói rõ trạng thái quan trọng. Nếu một test cần địa chỉ khác, có thể gọi `aCustomer(...)` với dữ liệu cụ thể mà không phải sửa fixture dùng chung.

### 5.1. Vì sao không dùng một object mutable dùng chung?

Không nên giữ một `static Customer` mutable rồi thay email hoặc cờ `active` giữa các test. Nếu test thay đổi object đó, lượt test khác có thể nhận dữ liệu đã bị biến đổi, đặc biệt khi JUnit chạy song song.

Với record bất biến như ví dụ, mỗi factory call tạo object độc lập. Nếu domain object phức tạp và mutable, factory vẫn nên trả instance mới hoặc builder mới cho mỗi test.

### 5.2. Khi nào cần Test Data Builder?

Với object chỉ có ba field, một factory nhỏ đủ dùng. Khi object có nhiều field, nested object và invariant phức tạp, Test Data Builder giúp mỗi test chỉ thay đổi field liên quan:

```java
Customer customer = CustomerBuilder.aCustomer()
        .withId("C-300")
        .withEmail("hoa@example.test")
        .inactive()
        .build();
```

Đây là minh họa cách dùng builder; nếu chọn áp dụng, builder cần được triển khai trong test source và phải tạo object hợp lệ ở `build()`. Không thêm một builder framework lớn cho object đơn giản chỉ để tạo một record.

## 6. Tái sử dụng stub mà không giấu Arrange

Đặt `CustomerWelcomeServiceTest.java` trong `src/test/java/com/example/customer/`:

```java
package com.example.customer;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class CustomerWelcomeServiceTest {
    @Mock CustomerRepository repository;
    @Mock WelcomeEmailSender sender;

    private CustomerWelcomeService service;

    @BeforeEach
    void setUp() {
        // Setup chung chỉ tạo SUT, không stub kịch bản.
        service = new CustomerWelcomeService(repository, sender);
    }

    private void givenCustomerExists(Customer customer) {
        when(repository.findById(customer.id()))
                .thenReturn(Optional.of(customer));
    }

    @Test
    void sendsEmailToActiveCustomer() {
        Customer customer = CustomerFixtures.anActiveCustomer();
        givenCustomerExists(customer);

        boolean sent = service.sendWelcome(customer.id());

        assertTrue(sent);
        verify(sender).sendWelcome("lan@example.test");
    }

    @Test
    void doesNotSendEmailToInactiveCustomer() {
        Customer customer = CustomerFixtures.anInactiveCustomer();
        givenCustomerExists(customer);

        boolean sent = service.sendWelcome(customer.id());

        assertFalse(sent);
        verifyNoInteractions(sender);
    }

    @Test
    void doesNotSendEmailWhenCustomerIsMissing() {
        when(repository.findById("C-404"))
                .thenReturn(Optional.empty());

        boolean sent = service.sendWelcome("C-404");

        assertFalse(sent);
        verifyNoInteractions(sender);
    }

    @Test
    void rejectsBlankIdBeforeCallingCollaborators() {
        assertThrows(IllegalArgumentException.class,
                () -> service.sendWelcome(" "));

        verifyNoInteractions(repository, sender);
    }
}
```

Mỗi test có thể đọc theo Given–When–Then:

- **Given:** tạo fixture và cấu hình đúng stub mà kịch bản cần.
- **When:** gọi một phương thức SUT.
- **Then:** assert kết quả và chỉ verify tương tác quan trọng.

Helper `givenCustomerExists(...)` chỉ gom một câu stubbing lặp lại. Khi đọc `givenCustomerExists(customer)`, người đọc vẫn biết repository được cấu hình để trả khách hàng ấy. Test `doesNotSendEmailWhenCustomerIsMissing()` giữ stub `Optional.empty()` ngay trong method vì đó là hành vi riêng cần làm nổi bật.

`@MockitoSettings(strictness = Strictness.STRICT_STUBS)` làm rõ mục tiêu phát hiện stub không dùng và mismatch. MockitoExtension quản lý phiên mock; test không cần `MockitoAnnotations.openMocks(...)` hoặc `MockitoSession` bổ sung.

## 7. Những gì nên tái sử dụng và những gì nên để tại test

| Có thể tái sử dụng | Nên giữ ngay trong test |
| --- | --- |
| Factory tạo entity hợp lệ với trạng thái có tên rõ | Stub phản hồi đặc biệt của một kịch bản |
| Builder cho object có nhiều field | Giá trị expected quyết định ý nghĩa assertion |
| Helper tạo SUT nếu nhiều test class thật sự dùng cùng quy tắc khởi tạo | Act và assertion chính |
| Helper Given có tên mô tả một stub đơn giản, lặp lại | Argument matcher khác thường hoặc stubbing cần giải thích |
| Hằng số dùng chung có ý nghĩa miền | Giá trị biên riêng cho một test |
| Hàm tạo dữ liệu mẫu bất biến | `verify(...)` thể hiện hợp đồng tương tác của kịch bản |

Một quy tắc thực tế: **nếu phải mở ba helper để hiểu một test chỉ có vài dòng, việc tái sử dụng đã đi quá xa**. Test nên đọc được như mô tả ngắn của hành vi, không phải như một chương trình cấu hình cần truy vết nhiều tầng.

### 7.1. Helper tốt có tên diễn đạt hành vi

```java
givenCustomerExists(customer);
givenCustomerDoesNotExist("C-404");
givenCustomerIsInactive(customer);
```

Những tên như `setup1()`, `prepare()`, `doMock()` không nói rõ state nào được tạo. Nếu helper cấu hình nhiều collaborator, hãy chia theo một hành vi có ý nghĩa thay vì một helper chung chung.

### 7.2. Không giấu expected value trong fixture

Tránh viết:

```java
assertEquals(CustomerFixtures.expectedWelcomeResult(),
        service.sendWelcome(customer.id()));
```

nếu `expectedWelcomeResult()` chỉ trả `true` hoặc `false`. Giá trị mong đợi nên xuất hiện trực tiếp trong assertion (`assertTrue(...)`, `assertFalse(...)`) để người đọc thấy ngay kết quả mà test bảo vệ.

## 8. Vì sao không stub mọi thứ trong `@BeforeEach`?

Giả sử tất cả test đều có stub:

```java
@BeforeEach
void setUp() {
    service = new CustomerWelcomeService(repository, sender);
    when(repository.findById("C-100"))
            .thenReturn(Optional.of(CustomerFixtures.anActiveCustomer()));
    when(repository.findById("C-404"))
            .thenReturn(Optional.empty());
}
```

Test kiểm tra ID blank không gọi repository. Hai stub trên đều không được dùng. Với strict stubbing, Mockito có thể báo `UnnecessaryStubbingException` khi kết thúc test. Chuyển sang `LENIENT` để mọi test xanh sẽ che mất cấu hình dư.

Cách tốt hơn:

```java
@BeforeEach
void setUp() {
    service = new CustomerWelcomeService(repository, sender);
}

@Test
void sendsEmailToActiveCustomer() {
    Customer customer = CustomerFixtures.anActiveCustomer();
    givenCustomerExists(customer);
    // Act và assert...
}
```

Stub chỉ được tạo khi test cần. Cách này làm dữ liệu gián tiếp minh bạch và giúp strict stubbing phát hiện khi test vô tình đi sai nhánh.

## 9. Những anti-pattern làm cấu hình test khó bảo trì

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| Một `@BeforeEach` stub mọi nhánh nghiệp vụ | Stub thừa, test không tự mô tả Given | Chỉ khởi tạo SUT ở setup; stub trong từng test |
| Một fixture mặc định mutable dùng chung | Thay đổi ở test này rò sang test khác | Factory trả object mới hoặc dùng object bất biến |
| Helper tên `prepare()` làm nhiều việc | Che stubbing, fixture và side effect | Chia helper theo hành vi có tên rõ |
| Builder khổng lồ cho object ba field | Tăng code hỗ trợ hơn cả domain object | Dùng factory hoặc constructor trực tiếp |
| Fixture tự chứa logic nghiệp vụ | Expected và SUT có thể cùng lặp lại một lỗi | Fixture chỉ tạo dữ liệu, expected độc lập |
| `reset(mock)` giữa các test | Che lỗi lifecycle và xóa stubbing/interaction ngoài ý muốn | Dùng mock mới theo test instance/lifecycle |
| Dùng `lenient()` mặc định | Bỏ qua stub dư và mismatch hữu ích | Giữ strict stubbing; sửa setup |
| Shared static mock | Invocation/stubbing có thể rò rỉ giữa test, xung đột khi chạy song song | `@Mock` theo test hoặc tạo mock mới |
| `verifyNoMoreInteractions()` ở mọi test | Khóa test vào các lời gọi phụ không thuộc hợp đồng | Verify đúng tương tác quan trọng |
| Helper vừa Act vừa Assert | Khó biết dòng nào làm test thất bại | Helper chỉ Arrange; giữ Act/Assert trong test |
| Một test kiểm tra quá nhiều trạng thái | Khó định vị lỗi và dễ sửa chồng chéo | Tách theo hành vi, dùng parameterized test khi cùng cấu trúc |

### 9.1. `reset()` không phải công cụ dọn dẹp mặc định

Mockito mock được tạo mới theo vòng đời test sẽ tự tách lịch sử invocation và stubbing giữa các test. Không cần gọi:

```java
reset(repository, sender);
```

để “làm sạch” sau mỗi test. Nếu phải reset giữa Act và Assert, có thể test đang cần kiểm tra lại một tương tác khác hoặc fixture đang được chia sẻ quá rộng. Hãy cân nhắc tách test hoặc tạo collaborator mới thay vì xóa trạng thái một cách khó theo dõi.

### 9.2. `lenient()` chỉ dành cho ngoại lệ có lý do

`lenient().when(...)` có thể hợp lệ trong một số setup dùng chung có chủ đích mà không phải kịch bản nào cũng đi qua stub đó. Tuy nhiên, nếu mọi test đều dùng lenient, thông báo stub dư và mismatch mất tác dụng.

Trước khi đánh dấu lenient, hãy kiểm tra:

1. Stub có thật sự cần ở test này không?
2. Có thể đưa stub về đúng test method không?
3. Có đang dùng matcher quá rộng để che sai đối số không?
4. Test có đang kiểm tra một chi tiết triển khai không còn thuộc hợp đồng?

## 10. Tái sử dụng cho nhiều kịch bản: khi nào dùng `@ParameterizedTest`?

Nếu nhiều trường hợp có cùng cấu trúc Given–When–Then nhưng chỉ thay đổi dữ liệu, parameterized test có thể giảm lặp mà vẫn giữ ý nghĩa:

```java
@ParameterizedTest
@CsvSource({
        "C-100, true",
        "C-200, false"
})
void resultMatchesCustomerStatus(String customerId, boolean active) {
    Customer customer = CustomerFixtures.aCustomer(
            customerId, customerId + "@example.test", active);
    givenCustomerExists(customer);

    assertEquals(active, service.sendWelcome(customerId));
}
```

Đoạn minh họa này nằm trong `CustomerWelcomeServiceTest` ở mục 6 và cần thêm import JUnit `ParameterizedTest`/`CsvSource`. Nếu muốn kiểm tra email được gửi hoặc không gửi, có thể dùng `if (active)` để verify; nhưng khi hai nhánh có assertion khác hẳn nhau, hai test có tên riêng đôi khi dễ đọc hơn.

Không biến mọi test thành parameterized test chỉ để giảm số method. Dùng nó khi các hàng thật sự kiểm tra **cùng một quy tắc** với dữ liệu khác nhau.

## 11. Một số quyết định thiết kế nhỏ nhưng quan trọng

### 11.1. Fixture có nên chứa mock không?

Thông thường không. `CustomerFixtures` nên tạo object miền thật, không khởi tạo `CustomerRepository`, không gọi `when(...)`, không giữ `Mockito.mock(...)`. Điều đó giữ fixture độc lập với framework và có thể dùng trong test khác.

### 11.2. Có nên tạo một lớp BaseTest cho cả module?

Chỉ khi nhiều test class thật sự chia sẻ một vòng đời hoặc quy tắc setup ổn định. Base class chứa nhiều field mock và stubbing ngầm có thể làm từng test class phụ thuộc vào chi tiết không nhìn thấy. Một fixture factory nhỏ hoặc helper composition thường rõ hơn kế thừa test class.

### 11.3. Có nên dùng `@InjectMocks`?

`@InjectMocks` tiện cho SUT đơn giản, nhưng constructor injection tường minh trong `@BeforeEach` có ưu điểm là người đọc thấy chính xác dependency nào được truyền vào:

```java
service = new CustomerWelcomeService(repository, sender);
```

Không cần dùng `@InjectMocks` chỉ vì Mockito hỗ trợ nó. Với SUT có nhiều dependency hoặc nhiều constructor, việc tạo rõ ràng còn giúp test phát hiện thay đổi constructor ngay lúc compile.

### 11.4. Dữ liệu mặc định nên hợp lệ

Factory như `anActiveCustomer()` nên trả dữ liệu hợp lệ cho domain. Khi test validation, tạo dữ liệu sai **một cách có chủ đích** ở test đó. Đừng để factory mặc định trả object thiếu email rồi mỗi test phải sửa nhiều field; điều đó làm Arrange dài và che mục đích.

## 12. Quy trình áp dụng vào test hiện có

1. **Đọc test đang lặp:** Xác định phần nào là dữ liệu miền, phần nào là mock, phần nào là stub.
2. **Tách fixture thuần:** Đưa cách tạo object hợp lệ vào factory/builder test source, không gắn Mockito vào.
3. **Thu gọn setup chung:** Giữ việc khởi tạo mock/SUT và cấu hình bất biến thật sự dùng trong mọi test.
4. **Đưa stub về kịch bản:** Mỗi test khai báo phản hồi gián tiếp mà nó cần.
5. **Đặt tên helper theo Given:** Helper chỉ gom một thao tác lặp lại, có tên diễn đạt chính xác hành vi.
6. **Giữ expected rõ ràng:** Expected value và assertion quan trọng xuất hiện ngay trong test.
7. **Bật strict stubbing:** Dùng thông báo stub thừa/mismatch để phát hiện setup sai.
8. **Đánh giá độ trừu tượng:** Nếu phải đi qua nhiều lớp helper mới hiểu một test, đưa một phần Arrange trở lại test method.
9. **Kiểm tra tính độc lập:** Test chạy riêng và chạy cùng suite đều phải có kết quả giống nhau, không dựa vào thứ tự thực thi.

## 13. Bài tập thực hành

1. **Rút gọn `@BeforeEach`:** Tạo một test class có ba stub trong setup chung. Chuyển stub vào đúng test cần chúng và giải thích vì sao test validation không còn stub thừa.
2. **Tạo fixture factory:** Viết `CustomerFixtures.anActiveCustomer()` và `anInactiveCustomer()`. Bảo đảm mỗi lần gọi trả object mới.
3. **Đặt tên helper:** Thay `prepare()` bằng `givenCustomerExists(customer)`. Chỉ ra thông tin người đọc có thể hiểu ngay từ tên mới.
4. **Giữ expected tại test:** Chuyển `expectedResult()` trả boolean ra khỏi fixture; dùng `assertTrue` hoặc `assertFalse` trực tiếp trong test.
5. **Thử strict stubbing:** Cố ý tạo một stub không được dùng và quan sát `UnnecessaryStubbingException`. Sửa bằng cách bỏ stub thừa, không chuyển cả class sang lenient.
6. **So sánh factory với builder:** Tạo một record ba field bằng factory và một entity nhiều field bằng builder. Giải thích vì sao không cần builder cho cả hai.
7. **Tìm trạng thái dùng chung:** Tạo static mutable fixture, thay đổi nó trong một test và quan sát test khác bị ảnh hưởng. Chuyển sang factory tạo object riêng.
8. **Giảm oververification:** Xóa `verifyNoMoreInteractions(...)` không phản ánh hợp đồng, giữ assertion kết quả và verify email gửi đúng địa chỉ.

### Checklist tự đánh giá

- [ ] Tôi phân biệt fixture data, mock và stubbing.
- [ ] Fixture factory chỉ tạo object miền, không cấu hình Mockito.
- [ ] `@BeforeEach` chủ yếu khởi tạo SUT và mock.
- [ ] Stub theo kịch bản được đặt trong test method hoặc helper Given có tên rõ.
- [ ] Factory/builder trả object mới, dữ liệu mặc định hợp lệ.
- [ ] Tôi không dùng shared static mock hoặc mutable fixture.
- [ ] Tôi không dùng `reset()` hoặc `lenient()` để che setup sai.
- [ ] Expected value và assertion chính dễ nhìn thấy trong test.
- [ ] Tôi chỉ verify tương tác có ý nghĩa với hợp đồng.
- [ ] Helper giảm lặp nhưng không khiến test phải lần theo nhiều tầng để hiểu.

**Ghi nhớ:** Tái sử dụng tốt làm phần lặp trở nên ngắn hơn mà vẫn giữ nguyên câu chuyện của test. Hãy dùng fixture factory/builder cho dữ liệu miền, giữ `@BeforeEach` ở mức khởi tạo mock và SUT, đặt stubbing theo từng kịch bản, và đặt tên helper theo hành vi Given. Khi người đọc có thể hiểu ngay dữ liệu, phản hồi mock, hành động và kết quả từ test method, cấu hình đã đủ gọn mà không che khuất ý nghĩa.
