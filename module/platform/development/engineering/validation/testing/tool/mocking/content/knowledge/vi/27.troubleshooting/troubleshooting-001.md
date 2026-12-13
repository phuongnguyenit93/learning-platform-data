# WantedButNotInvoked: lời gọi mong đợi không xảy ra

## 1. Hiểu đúng thông báo lỗi

Khi viết unit test Java với Mockito, ta có thể yêu cầu:

```java
verify(emailGateway).send(
        new WelcomeEmail("lan@example.test", "WELCOME_V1"));
```

Câu lệnh này **không gửi email**. Nó yêu cầu Mockito xác nhận lời gọi tương ứng đã được thực thi trên đúng mock. Nếu Mockito không tìm được invocation khớp, test sẽ thất bại.

Một thông báo điển hình:

```text
org.mockito.exceptions.verification.WantedButNotInvoked:
Wanted but not invoked:
emailGateway.send(
    WelcomeEmail[recipient=lan@example.test, templateCode=WELCOME_V1]
);
Actually, there were zero interactions with this mock.
```

Đây là **thông điệp minh họa**; chi tiết hiển thị tùy phiên bản Mockito và kiểu đối số. Ý nghĩa cốt lõi là: **lời gọi mà verification yêu cầu không có trong các invocation đã ghi nhận trên mock được kiểm tra**.

Đừng vội thêm một stubbing, đổi `times(1)` thành `times(0)` hoặc xóa `verify(...)` cho test xanh. Trước hết cần biết **theo hợp đồng nghiệp vụ, lời gọi đó có thực sự phải xảy ra không**.

Bài **“WantedButNotInvoked: lời gọi mong đợi không xảy ra”** thuộc chương **Chẩn đoán lỗi**, trong module thực hành test double và Mockito để cô lập dependency trong unit test Java. Nội dung sẽ đi từ cách đọc thông báo, ví dụ JUnit Jupiter thực tế, đến kỹ thuật tìm nguyên nhân mà không khiến test dễ vỡ khi refactor.

### Mục tiêu học tập

- Biết cách Mockito kiểm tra mock, phương thức, đối số, số lần và thời điểm invocation.
- Phân biệt **stubbing** với **verification** và hiểu vì sao `when(...).thenReturn(...)` không khiến lời gọi xảy ra.
- Chẩn đoán nhánh SUT không chạy, injection sai mock, mismatch arguments, verify quá sớm trong async.
- Phân biệt `WantedButNotInvoked` với `ArgumentsAreDifferent`, `UnnecessaryStubbingException` và lỗi số lần gọi.
- Sửa đúng lỗi production hoặc lỗi kỳ vọng test theo hợp đồng, không sửa mò matcher.

## 2. Những gì `verify(...)` thực sự kiểm tra

Với Mockito:

```java
verify(emailGateway).send(command);
```

mặc định tương đương:

```java
verify(emailGateway, times(1)).send(command);
```

Mockito tìm một invocation khớp theo những yếu tố:

| Yếu tố | Cần thỏa điều gì? | Ví dụ |
| --- | --- | --- |
| **Instance** | Chính mock mà SUT đã sử dụng | `emailGateway` chứ không phải một mock khác cùng interface |
| **Method** | Tên/chữ ký phương thức đúng | `send(...)` không phải `queue(...)` |
| **Arguments** | Các đối số thực tế khớp giá trị hoặc matcher | Đúng recipient và template |
| **Số lần** | Đáp ứng verification mode | Mặc định đúng một lần |
| **Thời điểm** | Invocation đã xảy ra trước lúc Mockito kiểm tra | Sau Act hoặc sau khi tác vụ async hoàn tất |

Nếu mock **không nhận lời gọi nào**, Mockito thường thông báo *zero interactions with this mock*. Nếu mock nhận phương thức khác hoặc đối số khác, thông báo có thể nêu những invocation thực tế hoặc lỗi verification khác. Không phải tất cả mismatch đều ném đúng class `WantedButNotInvoked`.

### Stubbing, Act và verification khác nhau

| Hành động | Vai trò | Có chứng minh SUT đã gọi mock chưa? |
| --- | --- | --- |
| `when(repository.findById(id)).thenReturn(data)` | Thiết lập phản hồi giả lập nếu lời gọi khớp | **Không** |
| `service.sendWelcome(id)` | Chạy nghiệp vụ thật, có thể gọi collaborator | Chưa đủ để biết lời gọi nào đã xảy ra |
| `verify(gateway).send(email)` | Kiểm tra invocation đã ghi nhận | **Có**, nếu verification pass |

Lời gọi được Mockito xử lý trong cú pháp `when(...)` dùng cho **khai báo stub**, không phải một invocation nghiệp vụ được tính như thể SUT đã thực hiện. **Một stub được khai báo không buộc SUT phải sử dụng nó.**

## 3. Quy trình chẩn đoán từng bước

```mermaid
flowchart TD
    A["verify(...) không tìm thấy invocation"] --> B{"Theo hợp đồng, có bắt buộc gọi không?"}
    B -->|Không| C["Sửa test: assert kết quả/không tương tác"]
    B -->|Có| D{"SUT đã tới nhánh cần gọi chưa?"}
    D -->|Chưa| E["Kiểm tra dữ liệu, return sớm, exception"]
    D -->|Có| F{"SUT dùng đúng mock đang verify?"}
    F -->|Không| G["Sửa wiring, dependency injection, lifecycle"]
    F -->|Có| H{"Invocation đã xảy ra trước verify?"}
    H -->|Chưa| I["Chờ completion async/reactive có bảo đảm"]
    H -->|Rồi| J{"Method/argument/quantity có khớp?"}
    J -->|Không| K["Đối chiếu Wanted và Actual"]
    J -->|Có| L["Kiểm tra lại scope/lịch sử invocation"]
```

Thứ tự trên giúp không nhảy ngay vào `any()` hoặc `lenient()`. Đặc biệt, nếu test mong một tương tác mà hợp đồng **cấm** nó, Mockito đang phản ánh đúng hành vi của SUT và chính test cần sửa.

## 4. Ví dụ tự chứa: dịch vụ gửi email chào mừng

Giả sử yêu cầu giả định của một dịch vụ:

- `customerId` phải khác `null` và không được blank.
- Không tìm thấy khách hàng: trả `false` và không gửi email.
- Khách hàng không đồng ý nhận email chào mừng: trả `false` và không gửi.
- Khách hàng đồng ý: gửi **đúng một** email với template `WELCOME_V1` và trả `true`.

Quy tắc này cho ta cả **nhánh phải có tương tác** lẫn **nhánh không được tương tác**, rất phù hợp để hiểu `WantedButNotInvoked`.

### 4.1. Domain và collaborator interfaces

Đặt mỗi khai báo `public` trong một file cùng tên thuộc thư mục `src/main/java/com/example/welcome/`.

`Customer.java`:

```java
package com.example.welcome;

public record Customer(
        String id, String email, boolean welcomeEmailOptIn) {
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

`WelcomeEmail.java`:

```java
package com.example.welcome;

public record WelcomeEmail(String recipient, String templateCode) {
    public WelcomeEmail {
        if (recipient == null || recipient.isBlank()
                || templateCode == null || templateCode.isBlank()) {
            throw new IllegalArgumentException("Invalid email command");
        }
    }
}
```

`CustomerDirectory.java`:

```java
package com.example.welcome;

import java.util.Optional;

public interface CustomerDirectory {
    Optional<Customer> findById(String customerId);
}
```

`EmailGateway.java`:

```java
package com.example.welcome;

public interface EmailGateway {
    void send(WelcomeEmail command);
}
```

Java record `WelcomeEmail` có `equals/hashCode` theo giá trị, nên trong test ta có thể tạo một instance expected mới để verify mà không cần `ArgumentCaptor` nếu chỉ quan tâm toàn bộ payload.

### 4.2. SUT thật với các nhánh `return` sớm

`WelcomeService.java`:

```java
package com.example.welcome;

import java.util.Objects;
import java.util.Optional;

public final class WelcomeService {
    private final CustomerDirectory directory;
    private final EmailGateway gateway;

    public WelcomeService(CustomerDirectory directory, EmailGateway gateway) {
        this.directory = Objects.requireNonNull(directory, "directory");
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public boolean sendWelcome(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }

        Optional<Customer> found = directory.findById(customerId);
        if (found.isEmpty()) {
            return false;
        }

        Customer customer = found.get();
        if (!customer.welcomeEmailOptIn()) {
            return false;
        }

        gateway.send(new WelcomeEmail(
                customer.email(), "WELCOME_V1"));
        return true;
    }
}
```

`gateway.send(...)` chỉ được gọi khi tìm thấy khách hàng **và** khách hàng đồng ý nhận email. Mockito không thay đổi nhánh `if` trong SUT để đáp ứng mong đợi của test.

## 5. Bộ test JUnit Jupiter + Mockito có thể chạy độc lập

File `src/test/java/com/example/welcome/WelcomeServiceTest.java`:

```java
package com.example.welcome;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class WelcomeServiceTest {
    @Mock CustomerDirectory directory;
    @Mock EmailGateway gateway;

    private WelcomeService service;

    @BeforeEach
    void setUp() {
        // MockitoExtension đã khởi tạo @Mock trước @BeforeEach.
        service = new WelcomeService(directory, gateway);
    }

    @Test
    void sendsEmailToCustomerWhoOptedIn() {
        when(directory.findById("U-42")).thenReturn(Optional.of(
                new Customer("U-42", "lan@example.test", true)));

        boolean sent = service.sendWelcome("U-42");

        assertTrue(sent);
        verify(gateway).send(new WelcomeEmail(
                "lan@example.test", "WELCOME_V1"));
    }

    @Test
    void doesNotSendWhenCustomerOptedOut() {
        when(directory.findById("U-99")).thenReturn(Optional.of(
                new Customer("U-99", "minh@example.test", false)));

        assertFalse(service.sendWelcome("U-99"));
        verifyNoInteractions(gateway);
    }

    @Test
    void doesNotSendWhenCustomerIsMissing() {
        when(directory.findById("U-404"))
                .thenReturn(Optional.empty());

        assertFalse(service.sendWelcome("U-404"));
        verifyNoInteractions(gateway);
    }

    @Test
    void invalidIdStopsBeforeCollaboratorCalls() {
        assertThrows(IllegalArgumentException.class,
                () -> service.sendWelcome(" "));

        verifyNoInteractions(directory, gateway);
    }
}
```

Ở nhánh thành công, `verify(gateway).send(...)` có ý nghĩa vì **gửi đúng một email tới đúng người là hợp đồng**. Ở các nhánh không gửi, `verifyNoInteractions(gateway)` diễn đạt chính xác yêu cầu. Không cần mock SMTP hoặc mở Spring context để kiểm thử logic của service.

### 5.1. Test sai có chủ đích tạo `WantedButNotInvoked`

Đoạn sau để học cách chẩn đoán, **không thêm nguyên trạng vào bộ test cần pass**:

```java
@Test
void deliberatelyFailsByExpectingEmailForOptedOutCustomer() {
    when(directory.findById("U-99")).thenReturn(Optional.of(
            new Customer("U-99", "minh@example.test", false)));

    assertFalse(service.sendWelcome("U-99"));

    // Sai về hợp đồng: khách hàng từ chối email thì không được gửi.
    verify(gateway).send(new WelcomeEmail(
            "minh@example.test", "WELCOME_V1"));
}
```

`WelcomeService` trả `false` trước dòng `gateway.send(...)`; mock gateway chưa nhận invocation. Vì vậy verification yêu cầu email có thể ném `WantedButNotInvoked`. **Lỗi nằm ở kỳ vọng test**, không phải trong SUT.

Sửa test thành:

```java
assertFalse(service.sendWelcome("U-99"));
verifyNoInteractions(gateway);
```

Nếu mục đích bài test vốn là kiểm tra **gửi thành công**, hãy thay dữ liệu đầu vào thành khách hàng opt-in và assert `true`. Không được sửa production code để gửi email trái quy tắc chỉ nhằm làm `verify(...)` pass.

## 6. Nguyên nhân 1: SUT không đi vào nhánh mong đợi

Đây là nguyên nhân cần kiểm tra trước tiên khi thông báo ghi **zero interactions**.

| Nhánh thực tế | Vì sao `send(...)` không xảy ra? | Test đúng cần kiểm tra |
| --- | --- | --- |
| `customerId` blank | SUT ném exception trước tra cứu | `assertThrows` và không tương tác |
| Directory trả `Optional.empty()` | SUT `return false` | Không gửi email |
| `welcomeEmailOptIn == false` | SUT chủ động bỏ qua email | Không gửi email |
| Directory ném exception | SUT thoát trước câu `gateway.send(...)` | Exception theo hợp đồng |
| SUT bị đổi điều kiện hoặc đối số | Nhánh sai có thể là bug | Kiểm tra input và điều kiện cụ thể |

Một cách chẩn đoán tốt là **assert kết quả SUT trước khi verify**:

```java
boolean sent = service.sendWelcome("U-42");
assertTrue(sent);

verify(gateway).send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

Nếu `assertTrue(sent)` đã thất bại, vấn đề nằm ở dữ liệu hoặc luồng nghiệp vụ trước khi đến `send(...)`. Hãy kiểm tra các câu `return` sớm thay vì chỉ nhìn vào Mockito.

### 6.1. Stub không được dùng và default answer

Ví dụ quên cấu hình repository:

```java
// Không có when(directory.findById("U-42")).
boolean sent = service.sendWelcome("U-42");
```

Với default answer của Mockito thông thường, phương thức trả `Optional<T>` chưa stub có thể nhận `Optional.empty()`. SUT thấy không có customer và trả `false`; do đó gateway không được gọi. Không nên giả định mọi phương thức chưa stub đều trả `null`, vì Mockito có xử lý riêng cho một số kiểu như `Optional` và collection.

Trường hợp stub sai ID:

```java
when(directory.findById("U-41")).thenReturn(Optional.of(
        new Customer("U-41", "lan@example.test", true)));

// SUT hỏi ID khác với ID mà mock được stub.
service.sendWelcome("U-42");
```

Với `MockitoExtension` và strict stubbing, sự khác biệt đối số này còn có thể bị phát hiện sớm dưới dạng `PotentialStubbingProblem`. Nó là vấn đề cấu hình stubbing, **không nên được giải quyết bằng matcher `anyString()` quá rộng** nếu đúng customer ID là một phần hợp đồng.

### 6.2. Có cần mock mọi dependency không?

Không. Chỉ stub những lời gọi thật sự cần cho nhánh đang kiểm thử. Với `customerId` trống, service từ chối trước khi hỏi directory, nên test không cần stub và nên kiểm tra không có tương tác:

```java
assertThrows(IllegalArgumentException.class,
        () -> service.sendWelcome(" "));

verifyNoInteractions(directory, gateway);
```

Điều này tránh `UnnecessaryStubbingException` và giúp mỗi test diễn đạt đúng kịch bản.

## 7. Nguyên nhân 2: verify nhầm instance mock

Mockito lưu lịch sử invocation **trên từng mock object**, không phải “theo interface” chung cho mọi mock `EmailGateway`.

Ví dụ sai có chủ đích:

```java
EmailGateway observedGateway = mock(EmailGateway.class);
EmailGateway actualGateway = mock(EmailGateway.class);

WelcomeService wrongWiring =
        new WelcomeService(directory, actualGateway);

when(directory.findById("U-42")).thenReturn(Optional.of(
        new Customer("U-42", "lan@example.test", true)));

wrongWiring.sendWelcome("U-42");

// Sai: SUT dùng actualGateway, test lại verify observedGateway.
verify(observedGateway).send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

Đây là đoạn minh họa bên trong test có sẵn `directory`; cần thêm static import `org.mockito.Mockito.mock`. SUT thật sự đã gọi một mock, nhưng **mock bị verify không nhận lời gọi nào**, nên có thể nhận `WantedButNotInvoked`.

Cách sửa không phải đổi thành một matcher rộng:

```java
EmailGateway gateway = mock(EmailGateway.class);
WelcomeService service = new WelcomeService(directory, gateway);

// Sau khi stub directory và chạy service:
verify(gateway).send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

### 7.1. Kiểm tra vòng đời và dependency injection

Các lỗi cấu hình thường dẫn đến verify nhầm mock:

- SUT được tạo **trước** khi `@Mock` được MockitoExtension hoặc MockitoSession khởi tạo.
- Test tạo mock A, nhưng constructor SUT lại nhận mock B hoặc một implementation thật.
- Dùng `@InjectMocks` nhưng không hiểu dependency nào được inject; SUT dùng field/constructor khác dự kiến.
- Tự gọi `MockitoAnnotations.openMocks(this)` bên cạnh `MockitoExtension`, gây nhầm lẫn chủ sở hữu lifecycle.
- Test tạo một `@Mock` độc lập nhưng SUT được Spring context quản lý bằng bean khác.
- Với Spring, cần phân biệt `@Mock` trong unit test với cơ chế **thay bean trong context**, chẳng hạn `@MockitoBean` ở những phiên bản Spring hỗ trợ.
- Test dùng hai spy/mock khác nhau của cùng class, rồi verify sai tham chiếu.

Ưu tiên constructor injection tường minh:

```java
@BeforeEach
void setUp() {
    service = new WelcomeService(directory, gateway);
}
```

Khi đó dễ xác nhận mock nào đang được SUT sử dụng. Không nên kiểm thử dependency injection bằng cách đoán từ tên field.

## 8. Nguyên nhân 3: method hoặc đối số thực tế khác kỳ vọng

Giả sử SUT gửi:

```java
gateway.send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

Nhưng test lại verify:

```java
verify(gateway).send(new WelcomeEmail(
        "minh@example.test", "WELCOME_V1"));
```

Lúc này đã có invocation của `send(...)` nhưng **argument không khớp**. Mockito có thể báo `ArgumentsAreDifferent` và hiển thị phần *Wanted*/*Actual*, hoặc một thông điệp verification khác tùy ngữ cảnh. Không nên đọc một chữ “wanted” rồi kết luận chưa từng có tương tác.

Các nguyên nhân thường gặp:

- Sai ID, email, template hoặc chữ hoa/chữ thường.
- `equals/hashCode` của object chưa được cài đặt theo giá trị.
- Matcher quá hẹp hoặc sai kiểu; ví dụ `eq("U-42")` nhưng method nhận `"U-43"`.
- Test dùng matcher typed như `anyString()` hoặc `any(WelcomeEmail.class)`, trong khi argument thực tế là `null`.
- SUT normalize hoặc chuyển đổi input theo yêu cầu nhưng expected chưa phản ánh.

### 8.1. Dùng matcher rộng để chẩn đoán, không để che lỗi

Nếu chưa biết `send(...)` có chạy hay không, tạm kiểm tra:

```java
verify(gateway).send(any(WelcomeEmail.class));
```

Cần static import `org.mockito.ArgumentMatchers.any`. Nếu verification rộng pass nhưng verification chính xác fail, nhiều khả năng vấn đề là **payload**. Sau khi tìm nguyên nhân, nên quay lại expected chính xác nếu recipient/template là hợp đồng.

### 8.2. Dùng `ArgumentCaptor` để quan sát payload thật

```java
ArgumentCaptor<WelcomeEmail> captor =
        ArgumentCaptor.forClass(WelcomeEmail.class);

verify(gateway).send(captor.capture());

assertEquals("lan@example.test", captor.getValue().recipient());
assertEquals("WELCOME_V1", captor.getValue().templateCode());
```

Cần import `org.mockito.ArgumentCaptor` và static import `org.junit.jupiter.api.Assertions.assertEquals`. Đoạn này được thực hiện **sau Act**.

**Giới hạn quan trọng:** nếu không có invocation `send(...)`, chính `verify(gateway).send(captor.capture())` vẫn thất bại. Captor chỉ lấy dữ liệu từ lời gọi **đã xảy ra**; không phải công cụ tạo lời gọi để sửa `WantedButNotInvoked`.

Trong ví dụ, `WelcomeEmail` là record nên có equality theo giá trị. Khi chỉ muốn kiểm tra toàn bộ payload, `verify(gateway).send(new WelcomeEmail(...))` thường ngắn hơn captor.

## 9. Nguyên nhân 4: verify quá sớm trong bất đồng bộ

Nếu SUT gửi email trong executor, `CompletableFuture` hoặc một reactive pipeline, test có thể đến `verify(...)` trước lúc task thực sự gọi gateway:

```java
// Minh họa một API bất đồng bộ KHÁC với WelcomeService đồng bộ ở trên.
CompletableFuture<Boolean> result = asyncService.sendWelcomeAsync("U-42");

// Có thể quá sớm nếu task chưa chạy tới gateway.send(...).
verify(gateway).send(expectedEmail);
```

`asyncService`, `expectedEmail` và method async là các biến/khái niệm của tình huống minh họa, không phải class hoàn chỉnh của mục 4.

**Ưu tiên chờ completion do contract của API cung cấp:**

```java
CompletableFuture<Boolean> result = asyncService.sendWelcomeAsync("U-42");

assertTrue(result.join());
verify(gateway).send(expectedEmail);
```

Mẫu này đúng **nếu việc future hoàn tất bảo đảm side effect gửi email đã hoàn tất**. Nếu SUT chạy một fire-and-forget task không nối vào future, `join()` không đồng bộ hóa task phụ; cần sửa thiết kế để có một completion signal quan sát được.

Với Reactor, chỉ tạo `Mono` cũng có thể chưa chạy pipeline:

```java
Mono<Boolean> result = reactiveService.sendWelcomeReactive("U-42");
// Chưa thể khẳng định gateway.send(...) đã xảy ra.
```

Cần subscribe và kiểm tra tín hiệu bằng công cụ phù hợp, chẳng hạn `StepVerifier`:

```java
StepVerifier.create(result)
        .expectNext(true)
        .verifyComplete();

verify(gateway).send(expectedEmail);
```

Đây là minh họa một SUT reactive riêng và cần Reactor Test. Tương tự future, việc publisher hoàn tất không tự bảo đảm mọi fire-and-forget side effect ở ngoài pipeline đã xong.

### 9.1. `timeout(...)` không thay cho đồng bộ hóa đúng

```java
verify(gateway, timeout(1_000)).send(expectedEmail);
```

Cần static import `org.mockito.Mockito.timeout`. Đây là verification chờ tối đa một khoảng thời gian để lời gọi khớp xuất hiện. Nó có thể hữu ích khi hệ thống không cung cấp completion signal tốt, nhưng:

- Nó chỉ chứng minh **invocation**, không chứng minh toàn bộ task đã hoàn tất.
- Dựa trên thời gian thực nên dễ chịu ảnh hưởng từ tải CI.
- Nó không xác minh chuỗi tín hiệu `onNext/onError/onComplete` của reactive publisher.

Tránh `Thread.sleep(...)` như một cách chờ “đủ lâu”; ưu tiên future completion, latch có điều kiện rõ hoặc StepVerifier khi test thực sự cần.

## 10. Nguyên nhân 5: số lần gọi hoặc phạm vi verify sai

| Trường hợp | Minh họa | Điều cần kiểm tra |
| --- | --- | --- |
| Không có invocation phù hợp | Mong `send(expected)` nhưng mock không được gọi | Branch, wiring, timing |
| Invocation có nhưng argument khác | Mong `lan@example.test`, thực tế `minh@example.test` | Actual argument và equality |
| Mong một lần, thực tế hai lần | `verify(gateway).send(expected)` | Có bug gửi trùng hay expectation quá chặt? |
| Mong hai lần, thực tế một lần | `verify(gateway, times(2)).send(expected)` | Có thiếu nghiệp vụ bắt buộc không? |
| Method khác được gọi | Mong `send(...)`, thực tế `queue(...)` | Kiểm tra hợp đồng của interface |
| Đúng method nhưng sai object | SUT gọi gateway A, test verify gateway B | Chỉnh đường truyền dependency |

Các tình huống trên có thể gây lỗi khác nhau như `TooManyActualInvocations`, `TooFewActualInvocations` hoặc `ArgumentsAreDifferent`, không phải luôn `WantedButNotInvoked`. Hãy đọc cả **expected** và **actual interactions**, không chỉ nhìn tên exception.

### 10.1. Khi nào dùng `never()`, `verifyNoInteractions`, `verifyNoMoreInteractions`?

| API | Kiểm tra điều gì? |
| --- | --- |
| `verify(gateway, never()).send(any())` | Không có invocation `send` khớp matcher đã nêu |
| `verifyNoInteractions(gateway)` | Hoàn toàn không có tương tác với gateway |
| `verifyNoMoreInteractions(gateway)` | Không còn invocation chưa được xác minh trên gateway, theo semantics verification của Mockito |

Test khách hàng từ chối nhận email có thể dùng `verifyNoInteractions(gateway)` vì **không gửi bất cứ email nào** là yêu cầu. Nhưng không nên mặc định thêm `verifyNoMoreInteractions(...)` vào mọi test: điều đó có thể khiến test dễ thất bại khi refactor không đổi hành vi nghiệp vụ.

Nếu test thật sự yêu cầu **không gọi** một method, dùng `never()` hoặc `verifyNoInteractions(...)` thích hợp. Đừng đổi `times(1)` sang `times(0)` chỉ vì muốn tránh báo lỗi khi yêu cầu thực tế bắt buộc phải gửi.

## 11. Đọc history invocation khi chưa rõ nguyên nhân

### 11.1. Quy trình đọc lỗi từ stack trace

1. Xác định **file và dòng `verify(...)` bị lỗi** trong test.
2. Đọc phần **Wanted** để biết mock, method và arguments nào được mong đợi.
3. Đọc phần **Actually**: hoàn toàn không tương tác hay có lời gọi khác?
4. Kiểm tra **kết quả Act** và nhánh `if/return/throw` trong SUT.
5. Xác nhận **đúng instance mock** được constructor hoặc framework inject.
6. Nếu async, kiểm tra điều kiện hoàn tất thay vì đoán thời gian.
7. Chỉ sau đó mới quyết định sửa SUT, sửa expected hoặc cấu hình test.

### 11.2. Xem invocations trên mock

Để hỗ trợ điều tra, có thể in danh sách lời gọi mà Mockito ghi nhận:

```java
System.out.println(
        Mockito.mockingDetails(gateway).printInvocations());
```

Cần import `org.mockito.Mockito`. Đây là mẹo debug tạm thời, không phải assertion mặc định; tránh log thông tin nhạy cảm hoặc khiến CI đầy log không cần thiết. Nếu không có lời gọi, hãy kiểm tra branch và wiring. Nếu có `send(...)` với email khác, hãy phân tích payload, không cố ép zero-interaction interpretation.

### 11.3. Khi nào cần breakpoint?

Một trình tự đặt breakpoint có ích:

- Ngay trước `service.sendWelcome(...)` trong test.
- Các câu `return` sớm của service.
- Dòng `gateway.send(...)` trong SUT.
- Dòng `verify(...)` sau Act.

Không cần sửa production code chỉ để thêm side effect phục vụ một test; ưu tiên assertion và invocation history trước.

## 12. Phân biệt với các lỗi Mockito liên quan

| Lỗi hoặc triệu chứng | Ý nghĩa chính | Cách khắc phục |
| --- | --- | --- |
| `WantedButNotInvoked` | Không tìm thấy invocation cần verify | Xem nhánh, object, timing và arguments |
| `ArgumentsAreDifferent` | Có lời gọi nhưng payload/argument không như expected | Đối chiếu Wanted/Actual |
| `UnnecessaryStubbingException` | Stub không được dùng dưới strictness | Xóa hoặc chuyển stub về test cần |
| `PotentialStubbingProblem` | Có dấu hiệu sai đối số giữa stub và lời gọi thực tế | Sửa ID/matcher/dữ liệu kịch bản |
| `TooManyActualInvocations` | Nhiều invocation khớp hơn mode yêu cầu | Kiểm tra gọi trùng, sửa kỳ vọng nếu phù hợp |
| `TooFewActualInvocations` | Ít invocation khớp hơn mode yêu cầu | Kiểm tra hành vi thiếu hoặc số lần mong đợi |
| `NoInteractionsWanted` | Test kiểm tra không có tương tác nhưng có tương tác | Xem điều cấm có thuộc hợp đồng không |

**Stubbing không phải verification.** Viết `when(directory.findById(...)).thenReturn(...)` mà SUT không dùng có thể dẫn tới lỗi strict stubbing. Ngược lại, việc verify gateway nhưng không có lời gọi là vấn đề verification. Một test có thể chứa cả hai lỗi, và lỗi nào xuất hiện đầu tiên tùy luồng thực thi.

## 13. Sửa theo nguyên nhân thay vì làm test xanh bằng mọi giá

### 13.1. Test đúng nhưng SUT sai

Nếu hợp đồng yêu cầu gửi email cho khách opt-in mà SUT bỏ qua lời gọi vì điều kiện sai, hãy sửa SUT và giữ assertion:

```java
assertTrue(service.sendWelcome("U-42"));
verify(gateway).send(new WelcomeEmail(
        "lan@example.test", "WELCOME_V1"));
```

Test đang giúp phát hiện regression có ý nghĩa.

### 13.2. SUT đúng nhưng test sai

Khách hàng đã opt-out nên không được nhận thư:

```java
assertFalse(service.sendWelcome("U-99"));
verifyNoInteractions(gateway);
```

Sửa **kỳ vọng**, không nới quy tắc nghiệp vụ chỉ để Mockito báo xanh.

### 13.3. Wiring sai

Truyền cùng mock mà test stub và verify vào SUT. Trong Spring test, dùng cơ chế thay bean đúng với phiên bản/framework nếu cần Spring context. Với unit test thông thường, constructor injection bằng tay là rõ ràng và nhanh hơn.

### 13.4. Verification sai thời điểm

Chờ `CompletableFuture` hoàn tất nếu nó đại diện cho toàn bộ hành vi cần quan sát; với Reactor, dùng subscriber/StepVerifier. Không thêm delay tùy ý trong SUT.

### 13.5. Verification không thuộc hợp đồng

Nếu test chỉ cần biết dữ liệu trả về đúng, không nhất thiết verify từng lượt gọi cache/repository. Chỉ kiểm tra tương tác thực sự là yêu cầu, như “gửi đúng một email” hoặc “không gửi email khi khách không opt-in”. Test sẽ ít bị ảnh hưởng khi thay đổi implementation bên trong.

## 14. Bài tập chẩn đoán

1. **Đọc thông báo:** `verify(gateway).send(expected)` thất bại và log ghi *zero interactions*. Nêu ba nhóm nguyên nhân cần kiểm tra đầu tiên và lý do.
2. **Nhánh sai kỳ vọng:** Tạo khách hàng `welcomeEmailOptIn=false`, gọi SUT rồi verify gửi email. Giải thích `WantedButNotInvoked` và sửa test.
3. **Thiếu stub:** Bỏ `when(directory.findById("U-42"))` trong test gửi thành công. Giải thích kết quả SUT và vì sao gateway không được gọi.
4. **Sai mock:** Tạo hai mock `EmailGateway`, inject mock A, verify mock B. Sửa setup bằng constructor injection rõ ràng.
5. **Sai payload:** SUT gửi `lan@example.test`, test mong `minh@example.test`. Dùng `ArgumentCaptor` để xem thực tế, rồi xác định lỗi ở code hay test theo yêu cầu.
6. **Gửi trùng:** SUT gọi `send(...)` hai lần trong khi test dùng `verify(gateway).send(command)`. Phân biệt kết quả với trường hợp không gọi lần nào.
7. **Async:** Giả sử API trả `CompletableFuture<Boolean>`. So sánh verify ngay sau khi gọi với verify sau `join()`; nêu điều kiện để `join()` bảo đảm đúng timing.
8. **Strict stubs:** Stub repository cho ID khác request SUT. Phân biệt `PotentialStubbingProblem` với `WantedButNotInvoked`.
9. **Không oververify:** Xóa `verifyNoMoreInteractions(...)` không phản ánh hợp đồng, giữ assertion outcome và verify hành vi gửi/không gửi quan trọng.

### Checklist tự đánh giá

- [ ] Tôi biết `verify(mock).method(...)` mặc định mong đúng một invocation.
- [ ] Tôi hiểu `thenReturn(...)` không tự tạo invocation nghiệp vụ.
- [ ] Tôi đọc phần **Wanted** và **Actual** của thông báo Mockito.
- [ ] Tôi kiểm tra các nhánh `return/throw` sớm trước khi sửa matcher.
- [ ] Tôi xác nhận SUT được inject đúng object mock đang verify.
- [ ] Tôi phân biệt hoàn toàn không có invocation với argument mismatch.
- [ ] Tôi chỉ dùng `ArgumentCaptor` cho lời gọi đã xảy ra.
- [ ] Tôi đợi completion đúng trong test async, không phụ thuộc `Thread.sleep`.
- [ ] Tôi phân biệt `never()`, `verifyNoInteractions` và `verifyNoMoreInteractions`.
- [ ] Tôi chỉ verify tương tác thuộc hợp đồng nghiệp vụ.

**Ghi nhớ:** `WantedButNotInvoked` nói rằng **lời gọi được mong đợi chưa được Mockito tìm thấy trên mock đang kiểm chứng**. Hãy chẩn đoán theo thứ tự: **hợp đồng có yêu cầu lời gọi không → SUT có vào nhánh đó không → đúng mock chưa → invocation đã kịp xảy ra chưa → method, đối số và số lần có khớp không**. Sửa đúng nguyên nhân giúp unit test phát hiện lỗi thật mà không trở nên dễ vỡ khi refactor.
