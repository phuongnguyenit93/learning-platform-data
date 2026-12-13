# MockMaker: cơ chế sinh mock và lựa chọn theo khả năng cần dùng

> **Công cụ và môi trường — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito cho phép dùng *test double* để cô lập phụ thuộc khi viết unit test Java: cấu hình phản hồi bằng stubbing, chọn đối số bằng argument matcher, kiểm tra tương tác với `verify` và đọc đối số bằng `ArgumentCaptor`. Nhưng để một lời gọi như `mock(MyType.class)` hoạt động, Mockito còn cần một **MockMaker**: thành phần quyết định *cách* tạo và chặn lời gọi đến đối tượng mock. Bài này giúp chọn cơ chế phù hợp với loại lớp cần mock và môi trường chạy test, đồng thời tránh dùng quyền năng mock quá mức khiến test dễ vỡ khi refactor.

## 1. MockMaker nằm ở đâu trong Mockito?

**`MockMaker`** là một SPI (*Service Provider Interface*) của Mockito, được biểu diễn qua `org.mockito.plugins.MockMaker`. Nó là phần mở rộng cấp hạ tầng dùng để tạo mock, cung cấp cách chặn lời gọi và hỗ trợ những thao tác đặc biệt tùy implementation. Phần lớn unit test **không cần tự triển khai** interface này; developer chỉ cần biết implementation đang được kích hoạt có khả năng gì.

Xét đoạn test:

```java
PaymentGateway gateway = mock(PaymentGateway.class);
when(gateway.charge("order-1")).thenReturn(true);

boolean charged = gateway.charge("order-1");

assertTrue(charged);
verify(gateway).charge("order-1");
```

Ở góc nhìn test, ta thấy `mock`, `when`, `thenReturn` và `verify`. Ở phía dưới, MockMaker tham gia tạo một đối tượng có thể ghi nhận lời gọi và điều hướng chúng qua Mockito. Mockito quản lý các thông tin stubbing và invocation để kiểm tra về sau. **MockMaker là cơ chế kỹ thuật, không phải một loại test double mới**.

```mermaid
flowchart TD
    A[JUnit test] --> B[Mockito: mock / spy / when / verify]
    B --> C[MockMaker được chọn]
    C --> D[Proxy dựa trên interface]
    C --> E[Subclass tạo lớp con]
    C --> F[Inline instrument mã bytecode]
    D --> G[Đối tượng mock mà SUT sử dụng]
    E --> G
    F --> G
    G --> H[Invocation và stubbing do Mockito quản lý]
```

Hai tầng cần tách biệt:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thiết kế bài test** | Có nên thay phụ thuộc? Cần stub đầu vào, assert kết quả hay verify một hiệu ứng? | Mock `PaymentGateway` và kiểm tra chỉ gọi thanh toán khi đơn hợp lệ. |
| **Cơ chế tạo mock** | Loại lớp/method này có thể bị chặn lời gọi trên JVM hiện tại không? | Dùng inline maker nếu thật sự cần mock lớp `final` hoặc static method. |

Đổi MockMaker có thể giúp Mockito mock được một lớp vốn bị hạn chế, nhưng **không tự làm bài test đúng hơn**: dùng quá nhiều `verify` trên lời gọi nội bộ vẫn khiến test giòn, dù dùng maker nào.

## 2. Ba cơ chế cần biết: proxy, subclass và inline

Mockito cung cấp các cơ chế có khả năng khác nhau. Với những phiên bản Mockito hỗ trợ các hằng tương ứng, có thể tham chiếu bằng `org.mockito.MockMakers.PROXY`, `SUBCLASS` và `INLINE`.

| MockMaker | Cơ chế khái quát | Phù hợp khi | Giới hạn chính |
| --- | --- | --- | --- |
| **PROXY** (`mock-maker-proxy`) | Dựa trên proxy của Java cho **interface**; chuyển lời gọi qua invocation handler. | Thiết kế theo interface, muốn tránh việc sinh/chỉnh bytecode cho lớp cụ thể. | Không mock trực tiếp concrete class, kể cả lớp không `final`. |
| **SUBCLASS** (`mock-maker-subclass`) | Tạo lớp con của kiểu cần mock, ghi đè phương thức có thể override để chặn lời gọi. | Chủ yếu mock interface và lớp thường; môi trường không thích hợp với inline instrumentation. | Không mock được lớp `final` hoặc phương thức `final`; không xử lý static/construction mocking. |
| **INLINE** (`mock-maker-inline`) | Dựa vào cơ chế instrument/redefine class trên JVM để chặn lời gọi, kể cả một số trường hợp không thể ghi đè bằng subclass. | Cần mock lớp `final`, phương thức `final`, static method hoặc lời gọi constructor ở code legacy. | Phụ thuộc khả năng instrumentation/agent và các giới hạn JVM, JDK, Android hoặc runtime cụ thể. |

**PROXY** ở đây là implementation MockMaker của Mockito dành cho interface; nó khác với khái niệm *mock object* trong thiết kế test. **SUBCLASS** không đồng nghĩa với Java dynamic proxy; nó cần tạo kiểu con và chỉ chặn được phương thức mà cơ chế kế thừa cho phép. **INLINE** thường được triển khai với Byte Buddy cùng Java instrumentation và có yêu cầu môi trường cao hơn.

### Ma trận khả năng

| Khả năng | PROXY | SUBCLASS | INLINE |
| --- | :---: | :---: | :---: |
| Mock interface | ✓ | ✓ | ✓ |
| Mock concrete class không `final` | — | ✓ | ✓ |
| Mock lớp `final` | — | — | ✓* |
| Stub/verify phương thức `final` | — | — | ✓* |
| Mock static method qua `mockStatic` | — | — | ✓* |
| Mock việc tạo đối tượng qua `mockConstruction` | — | — | ✓* |
| Không cần cơ chế instrument class của JVM | ✓ | ✓ | — |

*Dấu `✓*` nghĩa là **có hỗ trợ khi môi trường và phiên bản Mockito cho phép**, không phải bảo đảm mọi kiểu Java đều mock được. Ví dụ, native method, một số lớp lõi của JDK, class loader đặc biệt hoặc môi trường không cho phép instrumentation có thể vẫn bị giới hạn.*

Ma trận giúp quyết định ở **biên kỹ thuật**. Nó không có nghĩa là nên mock static method và constructor ở mọi nơi chỉ vì inline có khả năng làm điều đó.

## 3. Mặc định phụ thuộc phiên bản và môi trường

Một nguyên nhân gây nhầm lẫn là hướng dẫn Mockito ở các thời kỳ khác nhau có thể mô tả MockMaker mặc định khác nhau.

- Với **Mockito 5 trên JVM thông thường**, **inline mock maker là mặc định**. Phần lớn project không cần thêm một dependency `mockito-inline` chỉ để mock lớp `final`.
- Ở **các thế hệ Mockito cũ hơn**, subclass maker từng là mặc định; muốn mock một số thành phần `final`/static có thể cần bật inline maker hoặc thêm dependency đúng với thế hệ đang dùng.
- **Android, JVM bị hạn chế, native image và môi trường build tùy biến** có thể không có những khả năng instrumentation như một JVM máy chủ thông thường. Cần xác minh maker và runtime thực tế, không suy ra chỉ từ tên API.
- Module, classpath và nhiều dependency Mockito không đồng bộ phiên bản có thể làm maker được chọn khác với dự kiến.

Do đó, khi xem ví dụ trên blog hoặc trả lời lỗi ở dự án, luôn hỏi ba điều: **Mockito phiên bản nào, chạy bằng JVM nào, MockMaker nào đang hoạt động?** Đặc biệt, một thông báo lỗi “không mock được final class” có thể gợi ý rằng maker thực tế đang là subclass hoặc inline không khởi tạo được.

## 4. Lựa chọn theo khả năng cần dùng

### Trường hợp A: phụ thuộc là interface

Ví dụ một service nhận `UserDirectory` qua constructor:

```java
interface UserDirectory {
    boolean exists(String email);
}

final class RegistrationService {
    private final UserDirectory directory;

    RegistrationService(UserDirectory directory) {
        this.directory = directory;
    }

    boolean canRegister(String email) {
        return !directory.exists(email);
    }
}
```

Test chỉ cần stubbing theo dữ liệu nghiệp vụ và assertion trên kết quả:

```java
UserDirectory directory = mock(UserDirectory.class);
when(directory.exists("a@example.com")).thenReturn(false);

RegistrationService sut = new RegistrationService(directory);
assertTrue(sut.canRegister("a@example.com"));
```

Không cần static mocking hay chỉnh sửa class thật. Cả PROXY, SUBCLASS và INLINE đều có thể phù hợp; lựa chọn thường dựa vào cấu hình chung của project. Nếu project chủ động dùng proxy maker cho interface, không có lý do chuyển sang inline chỉ vì test dùng `when(...)` hoặc `verify(...)`.

### Trường hợp B: lớp hoặc phương thức `final`

Trong Java, lớp `final` không thể có lớp con, còn phương thức `final` không thể bị override. Vì vậy, subclass maker không có điểm chặn phù hợp; inline maker có thể xử lý nhiều trường hợp như sau:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import org.junit.jupiter.api.Test;
import org.mockito.MockMakers;

class FinalTypeMockTest {
    static final class FinalGreetingClient {
        final String greet(String name) {
            return "Hello " + name;
        }
    }

    @Test
    void stub_va_verify_final_method() {
        FinalGreetingClient client = mock(
                FinalGreetingClient.class,
                withSettings().mockMaker(MockMakers.INLINE));

        when(client.greet("Lan")).thenReturn("Xin chào Lan");

        assertEquals("Xin chào Lan", client.greet("Lan"));
        verify(client).greet("Lan");
    }
}
```

Đoạn test dùng **cấu hình maker theo từng mock** thông qua `withSettings().mockMaker(...)`, nếu phiên bản Mockito đang dùng có API này. Mục đích là chỉ rõ inline cho ví dụ; trên Mockito 5 JVM tiêu chuẩn, `mock(FinalGreetingClient.class)` thường đã dùng inline theo mặc định.

Nếu `FinalGreetingClient` là mã do mình sở hữu, trước khi chọn mock lớp final hãy cân nhắc tạo một interface nhỏ tại ranh giới nghiệp vụ và inject vào SUT. Điều đó thường giúp test mô tả hợp đồng ổn định hơn. Với thư viện bên thứ ba có API final mà không sửa được, inline có thể là lựa chọn thiết thực.

### Trường hợp C: static method trong code legacy

Lời gọi static là một phụ thuộc ẩn khi nó đọc đồng hồ, mạng, file hoặc trạng thái dùng chung. Inline maker có thể hỗ trợ `Mockito.mockStatic(...)` để kiểm soát lời gọi ấy trong phạm vi test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class LegacyClock {
    static Instant now() {
        return Instant.now();
    }
}

class ExpiryService {
    Instant expiresAt() {
        return LegacyClock.now().plusSeconds(900);
    }
}

class ExpiryServiceTest {
    @Test
    void co_dinh_thoi_gian_cho_legacy_code() {
        Instant fixed = Instant.parse("2026-01-15T10:00:00Z");

        try (MockedStatic<LegacyClock> clock = mockStatic(LegacyClock.class)) {
            clock.when(LegacyClock::now).thenReturn(fixed);

            assertEquals(fixed.plusSeconds(900),
                    new ExpiryService().expiresAt());
            clock.verify(LegacyClock::now);
        }
    }
}
```

`MockedStatic` là tài nguyên có phạm vi; khối `try-with-resources` bảo đảm đóng static mock, kể cả khi assertion thất bại. Static mocking của Mockito hoạt động trong phạm vi thread đã đăng ký, nên không nên giả định lời gọi phát sinh trên thread khác cũng sẽ bị chặn. Cũng không nên cố mock những API lõi như `System` hoặc `Thread` khi Mockito/JVM cảnh báo không hỗ trợ.

**Lựa chọn thiết kế tốt hơn nếu sửa được mã:** inject `java.time.Clock` vào `ExpiryService` và kiểm thử bằng `Clock.fixed(...)`. Khi đó test không cần biết lớp nghiệp vụ gọi `LegacyClock.now()` hay sử dụng một helper nào khác.

### Trường hợp D: constructor được gọi trực tiếp trong mã cũ

Nếu mã legacy cố định `new ExternalClient()` bên trong phương thức, inline maker có thể hỗ trợ `mockConstruction(ExternalClient.class)` để chặn đối tượng được tạo trong một phạm vi xác định. Ví dụ khái niệm:

```java
try (MockedConstruction<ExternalClient> created =
        mockConstruction(ExternalClient.class,
                (mock, context) -> when(mock.fetch()).thenReturn("ok"))) {

    String result = legacyService.load(); // load() gọi new ExternalClient().fetch()
    assertEquals("ok", result);
    assertEquals(1, created.constructed().size());
}
```

Ví dụ giả định `ExternalClient` và `legacyService` là thành phần sẵn có của ứng dụng; cần import `org.mockito.MockedConstruction`, `Mockito.mockConstruction`, `Mockito.when` và assertion JUnit. Constructor mocking nên được giữ trong phạm vi nhỏ, đóng ngay sau test. Nếu kiểm soát được code sản phẩm, inject `ExternalClient` hoặc một factory qua constructor thường đơn giản hơn và ít ràng buộc test vào cách tạo object.

## 5. Cấu hình MockMaker: mặc định, theo mock, theo classpath

Có ba mức cần phân biệt:

| Mức lựa chọn | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Mặc định của thư viện/runtime** | Mockito 5 JVM tiêu chuẩn thường dùng inline. | Áp dụng khi test chỉ gọi `mock(Foo.class)` và không có cấu hình thay thế. |
| **Thiết lập riêng cho một mock** | `mock(Foo.class, withSettings().mockMaker(MockMakers.SUBCLASS))` | Chỉ định cơ chế tạo **mock đó**, trong các phiên bản hỗ trợ API. |
| **Plugin trên classpath test** | Tệp `mockito-extensions/org.mockito.plugins.MockMaker` | Chọn implementation trên phạm vi cấu hình/plugin của lần chạy Mockito. |

Với cơ chế plugin, tệp thường đặt tại:

```text
src/test/resources/mockito-extensions/org.mockito.plugins.MockMaker
```

Nội dung tệp là **một** tên định danh maker, chẳng hạn:

```text
mock-maker-subclass
```

Khi cần maker khác, thay nội dung bằng `mock-maker-inline` hoặc `mock-maker-proxy` nếu phiên bản và runtime hỗ trợ; cũng có thể dùng tên class triển khai `MockMaker` tùy cấu hình. Không đặt cả ba giá trị trong cùng một tệp. Các artifact/plugin cung cấp maker cũng có thể kích hoạt chúng qua cơ chế classpath.

**Quan trọng:** Nếu nhiều thư viện hoặc thư mục test cung cấp các tệp plugin cùng đường dẫn, classpath có thể chọn tài nguyên không như dự tính. Khi kết quả lạ, kiểm tra cả dependency graph lẫn các tệp `mockito-extensions`. Một lựa chọn maker theo từng mock không tự động biến maker cấu hình cho `mockStatic` hoặc `mockConstruction` thành loại có hỗ trợ hai API này.

Một số dự án dùng Mockito 5 muốn quay về subclass để chạy trong môi trường bị giới hạn có thể cấu hình maker subclass hoặc dùng artifact plugin tương thích của Mockito. Hãy khóa phiên bản các module Mockito nhất quán và tránh trộn cấu hình của các thế hệ Mockito khác nhau.

### Ví dụ chọn PROXY khi chỉ cần interface

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

import org.mockito.MockMakers;

UserDirectory directory = mock(
        UserDirectory.class,
        withSettings().mockMaker(MockMakers.PROXY));
```

Đây là cách thể hiện lựa chọn hạ tầng rõ ràng trong một test minh họa. Với code ứng dụng thông thường, dùng maker mặc định nếu nó đã đáp ứng yêu cầu; tránh lặp lại `mockMaker(...)` ở hàng trăm test chỉ để “cho chắc”.

## 6. Những lỗi môi trường thường gặp và cách khoanh vùng

MockMaker có thể bị ảnh hưởng bởi phiên bản Mockito, Byte Buddy, JDK, chính sách Java agent, module system, môi trường CI hoặc Android. Những lỗi dưới đây cần được đọc theo **thông điệp cụ thể**, thay vì sửa bừa bằng cách thêm thư viện.

| Dấu hiệu | Điều cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không mock được một `final class` hoặc `final method`. | Maker hiện tại có phải SUBCLASS/PROXY? Phiên bản Mockito có hỗ trợ inline? | Nếu cần mock final, chọn INLINE trên JVM phù hợp; hoặc inject một interface thay cho kiểu final. |
| `mockStatic(...)` hoặc `mockConstruction(...)` báo maker không hỗ trợ. | Có đang bật subclass/proxy? Plugin nào xuất hiện trên classpath? | Dùng inline maker tương thích; nếu là code sản phẩm kiểm soát được, thay static/constructor call bằng injected dependency. |
| `Could not initialize inline Byte Buddy mock maker` hoặc thông báo thiếu instrumentation. | JVM có cho attach/redefine class? JDK/Mockito/Byte Buddy có tương thích? | Kiểm tra log gốc, runtime thật trong CI, chính sách agent và tài liệu của phiên bản đang dùng. |
| Cảnh báo dynamic agent loading trên JDK mới. | JVM cảnh báo tự attach agent trong quá trình test, hay đã thật sự chặn? | Phân biệt warning với failure; cân nhắc cấu hình startup Java agent được Mockito hỗ trợ theo tài liệu phiên bản/JDK hiện dùng. |
| Test chạy tại máy dev nhưng lỗi trên CI hoặc Android. | Khác biệt JDK, classpath, runtime, hạn chế instrumentation và fork test. | Xác định đúng môi trường; chọn maker được runtime hỗ trợ hoặc tách phụ thuộc qua interface. |
| Maker thực tế khác dự tính dù đã cấu hình. | Có nhiều bản Mockito hoặc nhiều tệp `org.mockito.plugins.MockMaker` không? | Loại bỏ cấu hình trùng lặp, đồng bộ dependency và xác nhận plugin được nạp. |

Trên các JDK mới, cơ chế gắn agent động có thể bị cảnh báo hoặc bị giới hạn tùy cấu hình. Việc thêm `-javaagent` cần được thực hiện theo hướng dẫn của phiên bản Mockito đang dùng, kèm đường dẫn artifact chính xác trong môi trường build. Không nên sao chép một cờ JVM từ dự án khác nếu chưa xác định nguyên nhân lỗi.

**Quy trình khoanh vùng ngắn:**

1. Xác định lời gọi gây lỗi: `mock`, `spy`, `mockStatic` hay `mockConstruction`.
2. Xác định đặc điểm loại cần mock: interface, concrete, `final`, static hay constructor.
3. Kiểm tra phiên bản Mockito/JDK và cấu hình maker thật sự đang được nạp.
4. Đối chiếu với ma trận khả năng ở mục 2, đồng thời đọc *root cause* của ngoại lệ.
5. Chỉ thay maker hoặc cấu hình JVM khi yêu cầu test cần khả năng đó; nếu có thể, cải thiện seam của thiết kế ứng dụng.

## 7. Không nhầm MockMaker với các tính năng test khác

| Thành phần | Vai trò | Có cần chọn inline chỉ vì dùng nó không? |
| --- | --- | --- |
| `mock()` / `@Mock` | Tạo đối tượng mock. | Không, nếu chỉ mock interface hoặc lớp thường. |
| `when(...).thenReturn(...)` | Quy định phản hồi (*stubbing*). | Không; nhiều maker hỗ trợ cùng API này. |
| `any()`, `eq()`, `argThat()` | Match tham số cho stubbing/verification. | Không. |
| `verify(...)`, `times(...)`, `never()` | Kiểm tra lời gọi và số lần tương tác. | Không. |
| `ArgumentCaptor` | Lấy đối số đã đi qua một mock để assert. | Không. |
| `spy(...)` | Theo dõi/có thể stub một đối tượng dựa trên hành vi thật. | Tùy kiểu đối tượng/method; spy lớp `final` có thể cần inline. |
| `mockStatic(...)`, `mockConstruction(...)` | Chặn lời gọi static hoặc tạo đối tượng trong phạm vi test. | Thường cần inline maker và runtime tương thích. |
| `MockitoExtension` của JUnit 5 | Quản lý vòng đời mock/strictness trong test JUnit. | Không tự quyết định cơ chế MockMaker. |

Một test có thể dùng `when(...)` trên mock tạo bằng PROXY, rồi `verify(...)` và `ArgumentCaptor` hoàn toàn bình thường. **Sự có mặt của matcher, captor hay verification không phải lý do chọn INLINE**. Lý do chọn maker chủ yếu là loại bytecode/lời gọi cần chặn và khả năng môi trường hỗ trợ.

## 8. Lựa chọn MockMaker và chất lượng thiết kế test

Một test dễ bảo trì thường mock ở **ranh giới phụ thuộc có ý nghĩa**: API ngoài tiến trình, gateway thanh toán, kho dữ liệu hoặc dịch vụ thông báo. Nó không cần mock mọi đối tượng Java trong đường thực thi.

Ví dụ, nếu `InvoiceService` nhận `PaymentGateway` qua constructor, test có thể cấu hình:

```java
when(paymentGateway.charge(any(PaymentRequest.class)))
        .thenReturn(PaymentResult.approved("tx-123"));

Invoice invoice = sut.issue(order);

assertEquals(InvoiceStatus.PAID, invoice.getStatus());
verify(paymentGateway).charge(any(PaymentRequest.class));
```

API `PaymentRequest`, `PaymentResult`, `InvoiceService` trong đoạn trên là kiểu minh họa của ứng dụng. Bài test kiểm tra trạng thái hóa đơn và hiệu ứng giao tiếp với gateway; không cần biết `InvoiceService` có gọi bao nhiêu helper nội bộ. Nếu cần kiểm tra nội dung request, dùng `ArgumentCaptor<PaymentRequest>` rồi assert các field nghiệp vụ. Cách dùng matcher, captor và verify này **không phụ thuộc riêng vào inline maker** nếu `PaymentGateway` là interface.

Ngược lại, nếu test phải `mockStatic` hàng loạt utility nội bộ, chặn mọi constructor và `verify` từng phương thức private thông qua đường vòng, đó có thể là dấu hiệu SUT giữ quá nhiều phụ thuộc ẩn. Inline giúp kiểm thử code legacy trong giai đoạn chuyển đổi, nhưng bản thân nó không giải quyết gốc rễ của coupling.

### Quy tắc lựa chọn thực tế

1. **Bắt đầu từ hợp đồng của SUT.** Nếu có thể inject interface, hãy test qua interface và assert hành vi quan sát được.
2. **Dùng maker mặc định khi đủ khả năng.** Tránh cấu hình hạ tầng cho từng mock không có yêu cầu đặc biệt.
3. **Chọn PROXY/SUBCLASS khi có lý do môi trường rõ ràng.** Chấp nhận giới hạn interface/final để giảm nhu cầu instrument class.
4. **Chọn INLINE khi thật sự cần final/static/construction mocking.** Kiểm tra JDK, plugin và chính sách agent; quản lý scope của static/constructor mock.
5. **Không để công cụ quyết định thiết kế.** Một unit test kiểm tra đúng kết quả và tương tác cần thiết sẽ bền hơn một test kiểm tra từng bước nội bộ, bất kể MockMaker nào.

## 9. Câu hỏi tự kiểm tra

**1. Mockito đã mock được interface bằng `mock()`. Muốn dùng `verify()` thì có bắt buộc chuyển sang INLINE không?**  
Không. `verify` là API kiểm tra tương tác của Mockito và hoạt động với mock được tạo bằng các maker thích hợp. Chỉ đổi maker nếu **loại lời gọi cần chặn** hoặc môi trường yêu cầu.

**2. Vì sao SUBCLASS không mock được một lớp `final`?**  
Vì cơ chế này cần tạo lớp con để chặn phương thức; Java không cho kế thừa lớp `final`.

**3. Một test dùng `mockStatic(LegacyClock.class)` rồi quên đóng static mock có vấn đề gì?**  
Static mock có thể tồn tại lâu hơn phạm vi test dự kiến trên thread đã đăng ký, làm các lời gọi sau chịu ảnh hưởng. Dùng `try-with-resources` để giới hạn vòng đời.

**4. Project Mockito 5 trên JVM tiêu chuẩn có cần luôn thêm `mockito-inline` mới mock được lớp final?**  
Không. Inline là mặc định trong Mockito 5 trên JVM tiêu chuẩn; cần kiểm tra ngoại lệ do plugin tùy chỉnh, runtime hoặc cấu hình dự án.

**5. Một unit test chỉ cần cố định thời gian để kiểm tra ngày hết hạn. Nên chọn `mockStatic(Instant.class)` hay `Clock.fixed(...)`?**  
Khi sửa được thiết kế, inject `Clock` và dùng `Clock.fixed(...)`. Test sẽ kiểm tra kết quả nghiệp vụ mà không phụ thuộc vào static API nội bộ.

**6. Nếu một test không thể chạy trên môi trường không cho instrumentation, nên xử lý thế nào?**  
Xác định khả năng thật sự cần; dùng PROXY/SUBCLASS cho kiểu hỗ trợ được hoặc đưa phụ thuộc qua interface/adapter. Tránh áp dụng cờ JVM một cách mù quáng.

**Ghi nhớ:** MockMaker là lớp cơ chế tạo/chặn lời gọi mock, không thay thế tư duy thiết kế test. **PROXY** cho interface, **SUBCLASS** cho kiểu có thể kế thừa, còn **INLINE** mở rộng khả năng với final/static/constructor khi JVM hỗ trợ. Hãy chọn theo khả năng cần dùng, nắm phiên bản và môi trường chạy test, rồi dành phần lớn sự chú ý cho stubbing đầu vào, assertion kết quả và verification đúng mức.
