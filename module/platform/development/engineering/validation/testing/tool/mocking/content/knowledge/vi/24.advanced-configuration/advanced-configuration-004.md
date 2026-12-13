# `extraInterfaces` và giới hạn khi bổ sung kiểu cho mock

## Mục tiêu học tập

Trong Mockito, một mock thường có **một kiểu chính**: `CustomerDirectory directory = mock(CustomerDirectory.class)`. Nhưng đôi khi mã Java cũ sử dụng một đối tượng đồng thời qua nhiều interface, hoặc kiểm tra `instanceof` để phát hiện một khả năng tùy chọn. Mockito cho phép tạo mock có thêm các interface thông qua `withSettings().extraInterfaces(...)`. Tính năng này rất hữu ích cho **những hợp đồng đa vai trò đã tồn tại**, nhưng không phải cách để tùy tiện gắn hành vi thật, vượt qua hệ thống kiểu Java hoặc thay thế thiết kế dependency injection.

Trong chương **Cấu hình nâng cao** của module thực hành test double và Mockito, bạn sẽ:

- Phân biệt **kiểu khai báo** của biến Java với **các interface mà mock hỗ trợ khi chạy**.
- Tạo mock đa interface bằng `mock(Primary.class, withSettings().extraInterfaces(Secondary.class))`.
- Ép kiểu sang interface bổ sung, stub và verify phương thức của từng interface trên **cùng một mock object**.
- Dùng `@Mock(extraInterfaces = {...})` với JUnit 5 và `MockitoExtension` khi phù hợp.
- Hiểu vì sao `extraInterfaces` **không tạo implementation thật** và không thay thế việc khai báo hợp đồng rõ ràng trong production.
- Nhận biết giới hạn với **final class**, **sealed interface**, kiểu không phải interface, phương thức xung đột, generic và Java module.
- Chọn khi nào cần giữ multi-role mock để kiểm thử code legacy, khi nào nên dùng **hai mock độc lập**, interface kết hợp hoặc adapter được inject.
- Viết assertion và verification vừa đủ để test không vỡ chỉ vì refactor nội bộ.

## 1. Một mock có thể mang nhiều interface nghĩa là gì?

Giả sử ứng dụng có hai interface độc lập:

```java
interface CustomerDirectory {
    String displayName(String customerId);
}

interface CorrelationCarrier {
    String correlationId();
}
```

Một đối tượng Java có thể thực hiện cả hai interface. Ví dụ, một adapter legacy vừa tra cứu khách hàng vừa mang correlation ID cho trace. Khi code production dùng đối tượng đó như `CustomerDirectory`, nó có thể phát hiện vai trò thứ hai qua `instanceof CorrelationCarrier`.

Một mock thông thường:

```java
CustomerDirectory directory =
    org.mockito.Mockito.mock(CustomerDirectory.class);
```

được tạo để đóng vai `CustomerDirectory`. Nó **không tự trở thành `CorrelationCarrier`** chỉ vì interface đó nằm trong cùng package hoặc có tên liên quan. Trong Java, việc một object có thể ép kiểu sang interface khác phụ thuộc **kiểu runtime của object**, không phụ thuộc điều mà test muốn xảy ra.

Với Mockito:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(CorrelationCarrier.class)
);
```

Mockito tạo một mock có kiểu chính là `CustomerDirectory`, đồng thời hỗ trợ interface bổ sung `CorrelationCarrier`. Do đó:

```java
boolean supported = directory instanceof CorrelationCarrier; // true
CorrelationCarrier trace = (CorrelationCarrier) directory;
```

**Lưu ý hai tầng kiểu:**

- Biến `directory` vẫn có **kiểu khai báo** `CustomerDirectory`. Trình biên dịch không tự cho phép gọi `directory.correlationId()`.
- **Object runtime** được Mockito tạo có thể được nhìn qua cả `CustomerDirectory` và `CorrelationCarrier`. Muốn gọi phương thức của interface thứ hai, cần cast hoặc khai báo một biến với kiểu đó.
- Hai biến sau cast là **hai tham chiếu tới cùng một object**, không phải hai mock độc lập.

## 2. `extraInterfaces` khác gì tạo hai mock riêng?

| Câu hỏi | Một mock với `extraInterfaces` | Hai mock riêng |
|---|---|---|
| Số object Mockito tạo | **Một** | **Hai** |
| Vai trò Java | Một object hỗ trợ nhiều interface | Mỗi object hỗ trợ interface đã mock |
| Stubbing và tương tác | Gắn với **cùng một mock** | Theo từng mock |
| `instanceof Secondary` trên primary | Có thể `true` | Thường `false` nếu primary chỉ được mock theo interface chính |
| Khi code cần **đúng một object** có hai vai trò | Hữu ích | Không mô phỏng cùng identity |
| Khi service cần hai dependency độc lập | Thường không cần | **Dễ hiểu hơn** |
| Rủi ro thiết kế | Che dependency ẩn; phụ thuộc cast/`instanceof` | Hợp đồng phụ thuộc tường minh |

Nếu constructor của service là `OrderService(Repository repository, EventPublisher publisher)`, cách tự nhiên là tạo **hai mock riêng**. Đừng ép một mock thực hiện cả hai interface chỉ để “tối ưu số lượng mock”.

`extraInterfaces` thích hợp khi **identity đa vai trò là một phần của hành vi cần kiểm thử**, hoặc khi làm việc với một API legacy mà object thực sự phải hỗ trợ thêm interface ở runtime.

## 3. SUT mẫu: một API legacy kiểm tra khả năng mở rộng

Để thấy giá trị cụ thể của cấu hình, ta dùng một service có nhánh phát hiện interface bổ sung. Đây là ví dụ về **mã cần bảo trì**, không phải mẫu thiết kế nên áp dụng đại trà cho code mới.

```java
interface CustomerDirectory {
    String displayName(String customerId);
}

interface CorrelationCarrier {
    String correlationId();
}

final class LegacyGreetingService {
    private final CustomerDirectory directory;

    LegacyGreetingService(CustomerDirectory directory) {
        this.directory = directory;
    }

    String greeting(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid customer ID");
        }

        String name = directory.displayName(customerId);
        if (name == null || name.isBlank()) {
            throw new IllegalStateException("Customer name unavailable");
        }

        String greeting = "Xin chào, " + name;

        if (directory instanceof CorrelationCarrier correlation) {
            return "[" + correlation.correlationId() + "] " + greeting;
        }

        return greeting;
    }
}
```

Service có hai nhánh:

1. Nếu `directory` **không hỗ trợ** `CorrelationCarrier`, trả lời chào bình thường.
2. Nếu `directory` **có hỗ trợ** `CorrelationCarrier`, lấy mã correlation để thêm vào chuỗi kết quả.

Điểm cần cô lập là **nguồn dữ liệu và correlation ID**, còn logic validation, rẽ nhánh và tạo lời chào phải chạy thật. Vì vậy, **không mock `LegacyGreetingService`**.

### Nhánh không có interface bổ sung

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class LegacyGreetingPlainMockTest {
    @Test
    void greetingWithoutOptionalCorrelation() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        when(directory.displayName("u-7")).thenReturn("An");

        String result =
            new LegacyGreetingService(directory).greeting("u-7");

        assertFalse(directory instanceof CorrelationCarrier);
        assertEquals("Xin chào, An", result);
    }
}
```

Dòng `assertFalse(directory instanceof CorrelationCarrier)` diễn đạt điều kiện cho **nhánh thiếu khả năng tùy chọn**. Assertion kết quả kiểm tra chính logic của SUT. Không cần ép thêm `verify` chỉ để chứng minh một stub đã có cơ hội được gọi nếu assertion đã bảo vệ yêu cầu chính.

## 4. Tạo multi-interface mock với `withSettings().extraInterfaces(...)`

Đây là test hoàn chỉnh cho **nhánh có correlation ID**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class LegacyGreetingExtraInterfaceTest {
    @Test
    void usesAdditionalInterfaceOnSameMock() {
        // Given: một mock mang cả hai interface ở runtime.
        CustomerDirectory directory = mock(
            CustomerDirectory.class,
            withSettings().extraInterfaces(CorrelationCarrier.class)
        );
        CorrelationCarrier correlation =
            (CorrelationCarrier) directory;

        when(directory.displayName("u-7")).thenReturn("An");
        when(correlation.correlationId()).thenReturn("REQ-17");

        // When: giữ SUT thật.
        String actual =
            new LegacyGreetingService(directory).greeting("u-7");

        // Then: service nhận ra khả năng tùy chọn.
        assertTrue(directory instanceof CorrelationCarrier);
        assertSame(directory, correlation);
        assertEquals("[REQ-17] Xin chào, An", actual);

        // Then: kiểm chứng hai lời gọi thuộc hai góc nhìn.
        verify(directory).displayName("u-7");
        verify(correlation).correlationId();
        assertTrue(Mockito.mockingDetails(correlation).isMock());
    }
}
```

**Cách đọc test:**

- `withSettings().extraInterfaces(CorrelationCarrier.class)` cấu hình **kiểu runtime** của mock.
- `(CorrelationCarrier) directory` là ép kiểu Java thông thường. Sau cast, test có thể stub/verify `correlationId()`.
- `when(directory.displayName(...))` và `when(correlation.correlationId())` là hai stub trên **một mock**.
- `assertSame(directory, correlation)` chứng minh hai tham chiếu trỏ đến đúng một object.
- `verify(directory)` và `verify(correlation)` quan sát hai lời gọi liên quan đến hợp đồng mà SUT thực hiện.
- `Mockito.mockingDetails(correlation).isMock()` xác nhận đối tượng ở góc nhìn interface phụ vẫn là một Mockito mock.

**Không nên kết luận** rằng Mockito đã tạo một adapter đầy đủ với logging, distributed tracing hay customer lookup thật. Tất cả phương thức đều vẫn có hành vi mock theo cấu hình; tên interface không tạo thêm side effect tự động.

## 5. Giới hạn kiểu tĩnh: compiler không “hiểu” extra interface

Cấu hình mock là **runtime concern**. Kiểu của biến Java vẫn có ý nghĩa:

```java
CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(CorrelationCarrier.class)
);

// Sai: CustomerDirectory không khai báo correlationId().
// directory.correlationId();

// Đúng: xem object qua interface bổ sung.
CorrelationCarrier correlation = (CorrelationCarrier) directory;
String id = correlation.correlationId();
```

Phép cast trên chỉ an toàn **vì test đã cấu hình và kiểm tra** mock có interface bổ sung. Nếu thay mock bằng `mock(CustomerDirectory.class)` mà quên cấu hình extra interface, cast có thể ném `ClassCastException`.

```java
CustomerDirectory plain = mock(CustomerDirectory.class);

// Cần kiểm tra trước khi cast nếu capability là tùy chọn.
if (plain instanceof CorrelationCarrier capability) {
    capability.correlationId();
}
```

Trong code mới, việc cần cast từ một dependency sang interface khác thường báo hiệu rằng **hợp đồng dependency chưa thật rõ**. Dùng `extraInterfaces` có thể giúp test code legacy, nhưng không nên dùng để hợp thức hóa mọi cast thiếu tường minh trong thiết kế mới.

### `instanceof` có được Mockito “giả lập” tùy ý không?

Không. `instanceof` là phép kiểm tra **kiểu runtime thực sự** của đối tượng. Mockito không cung cấp một stubbing kiểu `when(object instanceof X).thenReturn(true)` như một phương thức Java thông thường.

Nếu muốn SUT đi vào nhánh `instanceof CorrelationCarrier`, tạo một object **thực sự hỗ trợ interface ấy**: implementation thật, fake thực hiện cả hai interface hoặc Mockito mock với `extraInterfaces`.

## 6. Dùng `@Mock(extraInterfaces = ...)` với JUnit 5

Nếu test class dùng `MockitoExtension`, ta cũng có thể khai báo interface bổ sung ngay trên annotation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class LegacyGreetingAnnotatedMockTest {
    @Mock(extraInterfaces = {CorrelationCarrier.class})
    CustomerDirectory directory;

    @Test
    void usesCorrelationCapabilityFromAnnotatedMock() {
        CorrelationCarrier correlation =
            (CorrelationCarrier) directory;

        when(directory.displayName("u-7")).thenReturn("An");
        when(correlation.correlationId()).thenReturn("REQ-17");

        String actual =
            new LegacyGreetingService(directory).greeting("u-7");

        assertEquals("[REQ-17] Xin chào, An", actual);
        verify(correlation).correlationId();
    }
}
```

Ở đây, `MockitoExtension` khởi tạo trường `@Mock` theo metadata annotation. Test không cần gọi `MockitoAnnotations.openMocks(this)` riêng và không cần Spring ApplicationContext.

**Đừng nhầm `@Mock(extraInterfaces = ...)` với `@InjectMocks`:**

- `@Mock(extraInterfaces = ...)` chỉ **tạo mock hỗ trợ thêm kiểu interface**.
- `@InjectMocks` thử tạo SUT và đưa mock vào constructor/setter/field của SUT theo quy tắc Mockito. Nó **không** biến một mock thành Spring bean hay tự sửa hợp đồng phụ thuộc.
- Nếu constructor của SUT rõ ràng và ngắn, dùng `new LegacyGreetingService(directory)` thường dễ đọc hơn.

Với MockitoExtension hiện đại, strict stubbing vẫn áp dụng. Nếu bạn stub `correlationId()` nhưng thực hiện một nhánh không dùng đến interface phụ, Mockito có thể coi đó là **unused stubbing**. Giải pháp ưu tiên là **đưa stubbing vào test cần nó**, không phải vô hiệu hóa strictness cả lớp.

## 7. Thêm nhiều interface cùng lúc

`extraInterfaces` nhận danh sách một hoặc nhiều `Class<?>` **đại diện cho interface**:

```java
interface CorrelationCarrier {
    String correlationId();
}

interface TenantCarrier {
    String tenantId();
}

CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(
        CorrelationCarrier.class,
        TenantCarrier.class
    )
);

CorrelationCarrier trace = (CorrelationCarrier) directory;
TenantCarrier tenant = (TenantCarrier) directory;

when(trace.correlationId()).thenReturn("REQ-17");
when(tenant.tenantId()).thenReturn("TENANT-A");

assertEquals("REQ-17", trace.correlationId());
assertEquals("TENANT-A", tenant.tenantId());
```

Đoạn trên minh họa **cấu hình hai vai trò bổ sung**; cần import Mockito/JUnit phù hợp nếu đặt thành test method đầy đủ.

Khả năng hỗ trợ nhiều interface không biến việc tạo thêm vai trò thành một thiết kế mặc định tốt. Nếu một mock phải đóng năm, sáu vai trò khác nhau để test một service, có thể service đã phụ thuộc vào một object “làm tất cả” hoặc test đang cố nhồi nhiều trách nhiệm vào một fixture.

**Khuyến nghị:** chỉ thêm những interface mà kịch bản test thực sự cần để thể hiện một hợp đồng đa vai trò đã tồn tại.

## 8. Stub và verify từ hai góc nhìn vẫn dùng chung trạng thái mock

Vì chỉ có **một object**, việc ghi nhận tương tác không bị chia thành hai lịch sử độc lập chỉ vì ta cast nó sang interface khác.

```java
CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(CorrelationCarrier.class)
);
CorrelationCarrier correlation =
    (CorrelationCarrier) directory;

when(directory.displayName("u-7")).thenReturn("An");
when(correlation.correlationId()).thenReturn("REQ-17");

// Hai lời gọi trên cùng object Mockito.
directory.displayName("u-7");
correlation.correlationId();

verify(directory).displayName("u-7");
verify(correlation).correlationId();
```

Những hệ quả thực tế:

| Tác vụ | Ảnh hưởng trên multi-interface mock |
|---|---|
| `when(directory.method())` | Stub phương thức thuộc interface chính |
| `when(correlation.method())` | Stub phương thức thuộc interface bổ sung |
| `verify(directory)...` | Verify lời gọi từ góc nhìn chính |
| `verify(correlation)...` | Verify lời gọi từ góc nhìn phụ |
| `clearInvocations(directory)` | Xóa lịch sử invocation của **cùng mock object**, không chỉ một interface |
| `reset(directory)` | Đặt lại stubbing/tương tác của **cùng mock**, không tách riêng theo interface |
| `verifyNoInteractions(directory)` | Đánh giá các tương tác trên **toàn bộ mock object** |

Vì thế, nếu SUT đã gọi `correlation.correlationId()` thì `verifyNoInteractions(directory)` không thể PASS chỉ vì người viết test xem biến `directory` như kiểu `CustomerDirectory`. Đây là một object duy nhất.

**Không dùng `reset(...)` chỉ để “xóa dấu vết” trước khi chạy một test khác.** Với JUnit 5, nên tạo mock/fixture riêng cho từng test; reset thường làm test khó hiểu và có thể che setup sai. `clearInvocations` cũng không phải cách biến hai vai trò thành hai lịch sử độc lập.

## 9. Phương thức chưa stub không có hành vi thật chỉ vì được thêm interface

Tính năng `extraInterfaces` chỉ tác động đến **khả năng tương thích kiểu**, không sinh logic hữu ích cho interface mới.

```java
interface CorrelationCarrier {
    String correlationId();
}

CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(CorrelationCarrier.class)
);
CorrelationCarrier correlation =
    (CorrelationCarrier) directory;

// Không có khi correlationId() chưa được stub.
String id = correlation.correlationId(); // Thường là null với answer mặc định.
```

Với Mockito `RETURNS_DEFAULTS` thông thường, lời gọi chưa stub có thể trả `null`, `false`, `0` hoặc những giá trị mặc định tương ứng. Điều này có thể khiến test PASS **sai mục tiêu** nếu logic SUT coi giá trị mặc định như một trạng thái nghiệp vụ hợp lệ.

Ví dụ, nếu test chỉ kiểm tra:

```java
assertTrue(directory instanceof CorrelationCarrier);
```

thì nó mới chứng minh **kiểu runtime của mock**. Nó chưa chứng minh `LegacyGreetingService` lấy đúng correlation ID, ghép chuỗi đúng hoặc xử lý name rỗng đúng. Cần gọi **SUT thật**, stub dữ liệu phân biệt được đúng–sai, rồi assert kết quả nghiệp vụ.

### Interface có default method thì sao?

Một interface có thể khai báo `default` method có code Java thật. Nhưng với mock dùng default answer thông thường, **đừng mặc nhiên cho rằng default method sẽ chạy thật** chỉ vì interface đã được thêm. Nếu cần kiểm tra logic của default method, hãy cân nhắc dùng implementation/fake thật hoặc cấu hình cách gọi real method phù hợp, rồi xác minh behavior cụ thể.

Một interface bổ sung **không** biến mock thành spy. Spy có ngữ nghĩa gọi hành vi thật của object được spy theo những điều kiện cụ thể; multi-interface mock chủ yếu vẫn là một mock với các phương thức được stub/verify.

## 10. Khi nào `extraInterfaces` có thể tạo lỗi hoặc không khả thi?

### 10.1. Chỉ truyền interface, không phải class thông thường

`extraInterfaces` dùng để **bổ sung interface**. Ví dụ:

```java
// Không hợp lệ về ý tưởng: String là class, không phải interface.
// withSettings().extraInterfaces(String.class);
```

Mockito có thể từ chối cấu hình không hợp lệ khi tạo mock. Nó không phải một cơ chế “đa kế thừa class” và không thể làm một object đồng thời kế thừa hai class Java tùy ý.

### 10.2. Xung đột phương thức giữa các interface

Hai interface độc lập có thể khai báo phương thức cùng tên/cùng tham số nhưng **kiểu trả về không tương thích**:

```java
interface TextStatus {
    String status();
}

interface NumberStatus {
    int status();
}
```

Một class Java không thể cung cấp một phương thức `status()` vừa trả `String` vừa trả `int` theo cùng chữ ký đối số. Nếu cố ghép hai interface có chữ ký mâu thuẫn trên một mock, việc sinh mock class có thể thất bại hoặc không thể có semantics Java hợp lệ.

Mockito không giải quyết xung đột thiết kế interface bằng cách tự tạo hai phương thức runtime độc lập dựa chỉ trên kiểu trả về. Khi gặp xung đột, dùng các adapter **tách vai trò**, thay đổi hợp đồng hoặc dùng hai mock độc lập nếu SUT có hai dependency riêng.

### 10.3. Final class và lựa chọn MockMaker

Mockito hiện đại có khả năng mock nhiều class `final` thông qua **inline mock maker** trên JVM được hỗ trợ. Nhưng **điều đó không đồng nghĩa** mock một final class có thể tự do **bổ sung interface**.

Với cơ chế inline thường dùng, một số kết hợp như **final class + `extraInterfaces`** không được hỗ trợ, bởi việc thêm interface cần cơ chế tạo/biến đổi kiểu khác với việc chỉ intercept phương thức trên final class.

```java
final class FinalLegacyClient {
    String fetch() {
        return "REAL";
    }
}

// Có thể bị Mockito từ chối trong cấu hình/mock maker phù hợp:
// FinalLegacyClient client = mock(
//     FinalLegacyClient.class,
//     withSettings().extraInterfaces(CorrelationCarrier.class)
// );
```

Không nên kết luận “Mockito 5 mock được final nên chắc extraInterfaces cũng chạy”. Khi gặp lỗi, hãy kiểm tra **kiểu chính có final không, danh sách extra interfaces, MockMaker, JDK và thông báo gốc**, thay vì vội đánh dấu test lenient.

### 10.4. Sealed interface và giới hạn của Java

Java 17 hỗ trợ `sealed interface` với danh sách kiểu triển khai được cho phép. Một mock class mới do framework tạo **không tự có quyền** implement bất kỳ sealed interface nào; cơ chế kiểu Java áp đặt ràng buộc.

Nếu một role bổ sung là `sealed`, đừng mặc định `extraInterfaces(SealedRole.class)` sẽ được hỗ trợ. Hướng đúng có thể là **dùng implementation được phép**, test qua một interface không sealed ở ranh giới phù hợp hoặc thiết kế adapter thực sự.

### 10.5. Generic type và type erasure

`extraInterfaces` nhận các `Class<?>`. Một class token như `Handler.class` không mang đủ tham số generic `Handler<Invoice>` ở runtime:

```java
interface Handler<T> {
    void handle(T value);
}

// Handler.class chỉ biểu diễn raw class token ở runtime.
// Không có cú pháp Handler<Invoice>.class trong Java.
```

Việc cast một multi-interface mock sang `Handler<Invoice>` có thể cần kiểm tra kiểu hoặc gây unchecked warning tùy biểu thức. Đừng coi cast sang generic interface là bằng chứng mock bảo đảm đúng loại payload lúc chạy. Nếu generic có ý nghĩa nghiệp vụ, hãy giữ chữ ký type-safe ở production và kiểm tra đối số bằng matcher/captor có kiểu phù hợp.

### 10.6. Giới hạn module, class loader và môi trường

Mockito có thể cần tạo lớp mới, dùng proxy hoặc instrumentation tùy mock maker/kiểu mock. Hệ thống Java module, class loader, các kiểu không mở quyền truy cập thích hợp, Android/native-image hoặc môi trường hạn chế bytecode có thể làm cấu hình thất bại.

Nếu bài test chỉ cần kiểm tra một service đơn giản nhưng yêu cầu nhiều cờ JVM, agent và cấu hình đặc biệt để ghép interface, hãy đánh giá lại liệu **hai interface được inject rõ ràng** có phù hợp hơn không.

## 11. `extraInterfaces` không thay thế `mockStatic` hoặc `mockConstruction`

Ba API của Mockito phục vụ ba vấn đề khác nhau:

| API | Mục đích | Có cùng ý nghĩa với extra interface không? |
|---|---|---|
| `withSettings().extraInterfaces(...)` | Thêm **interface runtime** cho một **mock instance** | Chính nó |
| `mockStatic(Utility.class)` | Intercept **lời gọi static** trong scope phù hợp | **Không** |
| `mockConstruction(Client.class)` | Intercept **lời gọi constructor** trong scope phù hợp | **Không** |
| `@InjectMocks` | Thử inject mock/spy vào SUT | **Không** |
| `@MockitoBean` / `@MockBean` | Thay mock bean trong Spring Test Context tương ứng | **Không** |

Thêm `CorrelationCarrier` cho một mock instance không thay đổi phương thức static của class, không chặn `new Client()`, cũng không tự đăng ký bean vào Spring. Khi cần cô lập dependency, hãy chọn **đúng ranh giới**: instance dependency, static API, constructor hoặc bean framework.

Trong code mới, constructor injection của interface nhỏ thường là lựa chọn tốt hơn việc phụ thuộc vào nhiều cơ chế mocking đặc biệt.

## 12. Khi service nhận hai dependency, dùng hai mock riêng rõ hơn

So sánh trường hợp legacy ở mục 3 với thiết kế mới sau:

```java
interface CustomerDirectory {
    String displayName(String customerId);
}

interface CorrelationProvider {
    String correlationId();
}

final class GreetingService {
    private final CustomerDirectory directory;
    private final CorrelationProvider correlation;

    GreetingService(
            CustomerDirectory directory,
            CorrelationProvider correlation) {
        this.directory = directory;
        this.correlation = correlation;
    }

    String greeting(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid customer ID");
        }
        String name = directory.displayName(customerId);
        return "[" + correlation.correlationId() + "] Xin chào, " + name;
    }
}
```

Test với **hai mock độc lập**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class GreetingServiceTest {
    @Test
    void showsNameAndCorrelationId() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        CorrelationProvider correlation =
            mock(CorrelationProvider.class);

        when(directory.displayName("u-7")).thenReturn("An");
        when(correlation.correlationId()).thenReturn("REQ-17");

        GreetingService service =
            new GreetingService(directory, correlation);

        assertEquals(
            "[REQ-17] Xin chào, An",
            service.greeting("u-7")
        );
        verify(directory).displayName("u-7");
        verify(correlation).correlationId();
    }
}
```

So với `LegacyGreetingService`, dependency đã rõ hơn:

- **Không cần cast** hoặc dựa vào `instanceof`.
- Mỗi interface có **một trách nhiệm**; test dễ hiểu vì từng mock có vai trò riêng.
- Có thể thay một dependency mà không ảnh hưởng interface khác.
- Không phụ thuộc giới hạn MockMaker khi thêm interface động cho cùng một object.
- Refactor implementation ít có nguy cơ thay đổi nhánh dựa trên kiểu runtime.

**Ngoại lệ chính đáng:** nếu hợp đồng production thật sự đòi **một object duy nhất** vừa là `CustomerDirectory` vừa là `CorrelationCarrier` (chẳng hạn tích hợp SDK legacy), không nên tạo hai object để test một yêu cầu identity khác thực tế. Khi đó multi-interface mock hoặc một fake thực hiện cả hai là lựa chọn đúng hơn.

## 13. Dùng fake thực hiện hai interface khi cần hành vi có trạng thái

Một multi-interface mock có thể stub và verify được, nhưng trong bài test cần **trạng thái thực sự thay đổi**, một fake nhỏ có thể dễ hiểu hơn:

```java
final class FakeCorrelatedDirectory
        implements CustomerDirectory, CorrelationCarrier {

    private final java.util.Map<String, String> names =
        new java.util.HashMap<>();
    private final String correlationId;

    FakeCorrelatedDirectory(String correlationId) {
        this.correlationId = correlationId;
    }

    void putName(String customerId, String name) {
        names.put(customerId, name);
    }

    @Override
    public String displayName(String customerId) {
        return names.get(customerId);
    }

    @Override
    public String correlationId() {
        return correlationId;
    }
}
```

Unit test không cần Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class LegacyGreetingWithFakeTest {
    @Test
    void usesSameRealFakeThroughBothInterfaces() {
        FakeCorrelatedDirectory directory =
            new FakeCorrelatedDirectory("REQ-17");
        directory.putName("u-7", "An");

        String result =
            new LegacyGreetingService(directory).greeting("u-7");

        assertEquals("[REQ-17] Xin chào, An", result);
    }
}
```

Fake phù hợp khi test cần những quy tắc thật, ví dụ tra cứu dữ liệu đã lưu, giữ trạng thái theo ID hoặc thay đổi state qua nhiều lời gọi. Tuy nhiên, fake cũng có chi phí: nó là một implementation cần duy trì và **không thay thế integration test** với directory/SDK thật.

**Lựa chọn thực dụng:**
- Test một nhánh `instanceof` và một lời gọi đơn giản: multi-interface mock thường đủ.
- Test một luồng stateful dài: fake nhỏ có thể dễ bảo trì hơn hàng loạt `thenReturn(...)`.
- Test service mới có hai dependency độc lập: hai mock riêng qua constructor.

## 14. Những điều không nên kiểm tra quá mức

Một test dễ vỡ thường xuất hiện khi người viết verify toàn bộ implementation:

```java
verify(directory).displayName("u-7");
verify(correlation).correlationId();
// verifyNoMoreInteractions(directory); // Có thật sự cần không?
```

Vì `directory` và `correlation` cùng chỉ đến một mock, `verifyNoMoreInteractions(directory)` sẽ xem xét các tương tác trên toàn bộ object đó, không chỉ phần `CustomerDirectory`. Dùng nó chỉ khi hợp đồng thực sự quy định **không có tương tác nào khác**.

Trong test nghiệp vụ, thường nên ưu tiên:

1. **Giữ SUT thật**, không stub chính logic đang kiểm tra.
2. Stub dữ liệu đầu vào có khả năng phân biệt đúng/sai, ví dụ `"u-7"` và `"REQ-17"`.
3. Assert **kết quả** mà caller quan sát được.
4. Verify **tương tác có ý nghĩa**, chẳng hạn correlation ID chỉ được yêu cầu khi capability tồn tại, nếu đó là yêu cầu.
5. Không verify từng helper nội bộ hoặc reset mock chỉ vì test đang dùng cấu hình nâng cao.

Nếu service được refactor để chuẩn bị greeting trước khi gọi correlation, nhưng kết quả vẫn đúng và hợp đồng không quy định thứ tự, test **không nên thất bại** chỉ vì thứ tự implementation thay đổi.

## 15. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `ClassCastException` khi ép kiểu interface phụ | Mock không được tạo với `extraInterfaces` cần thiết | Kiểm tra cấu hình hoặc dùng `instanceof` trước cast |
| `directory.correlationId()` không compile | Biến có kiểu tĩnh `CustomerDirectory` | Ép kiểu sang interface phụ hoặc đổi hợp đồng production |
| Mock creation FAIL vì extra type không hợp lệ | Truyền **class** thay vì interface | Chỉ đưa interface hợp lệ vào `extraInterfaces` |
| Mockito không mock được final class cùng extra interface | Kết hợp final/mock maker/extra interface bị hạn chế | Ưu tiên interface/adapter, xem cấu hình MockMaker |
| Mock creation FAIL khi ghép interfaces | Phương thức xung đột hoặc giới hạn sealed/module | Tách vai trò, sửa hợp đồng, dùng implementation cho phép |
| `correlationId()` trả `null` | Phương thức chưa stub, Mockito dùng default answer | Stub dữ liệu cụ thể trước khi gọi SUT |
| `UnnecessaryStubbingException` | Stub interface phụ trong test đi nhánh không sử dụng nó | Đưa stub vào đúng kịch bản; không vội `lenient()` |
| `verifyNoInteractions(directory)` FAIL dù chỉ dùng interface phụ | Hai góc nhìn vẫn cùng một mock | Chỉ verify đúng hợp đồng; hiểu lịch sử invocation chung |
| Test chỉ assert `instanceof` PASS nhưng nghiệp vụ sai | Chỉ kiểm tra kiểu, chưa chạy SUT | Gọi SUT thật và assert kết quả |
| Test cần thêm rất nhiều extra interfaces | Object/SUT có quá nhiều trách nhiệm | Tách dependency hoặc dùng adapter rõ vai trò |
| Dùng `@Mock` và chờ bean Spring thay đổi | Mockito mock không tự ghi đè Spring context | Chọn đúng cơ chế Spring Test nếu đang test context |

## 16. Bài tập mutation: test có đang bảo vệ hành vi thật không?

### Mutation A — xóa nhánh khả năng tùy chọn

Trong `LegacyGreetingService.greeting(...)`, tạm đổi:

```diff
- if (directory instanceof CorrelationCarrier correlation) {
-     return "[" + correlation.correlationId() + "] " + greeting;
- }
  return greeting;
```

Test `usesAdditionalInterfaceOnSameMock` phải **FAIL** vì output thiếu `[REQ-17]`. Test chỉ assert `directory instanceof CorrelationCarrier` sẽ **vẫn PASS**, chứng tỏ nó chưa bảo vệ logic SUT.

### Mutation B — dùng sai correlation ID

```diff
- return "[" + correlation.correlationId() + "] " + greeting;
+ return "[FIXED]" + greeting;
```

Assertion kết quả phải FAIL; `verify(correlation).correlationId()` cũng phát hiện thiếu lời gọi. Hãy dùng những dữ liệu stub đủ đặc trưng để nhận diện sai lệch thay vì chuỗi mặc định.

### Mutation C — bỏ tra cứu khách hàng

```diff
- String name = directory.displayName(customerId);
+ String name = "An";
```

Nếu test chỉ dùng ID `"u-7"` và dữ liệu cố định `"An"`, assertion kết quả có thể vô tình vẫn PASS. Thêm test với ID/tên khác hoặc verify tại ranh giới khi tra cứu đúng ID thực sự thuộc hợp đồng; không mặc định mọi helper cần verify.

Sau mỗi mutation, **khôi phục mã đúng**. Mục tiêu của mutation là đánh giá khả năng phát hiện lỗi của test, không phải buộc test phụ thuộc càng nhiều chi tiết implementation càng tốt.

## 17. Checklist trước khi sử dụng `extraInterfaces`

1. **Có lý do thật cho một object đa vai trò không?** Nếu service chỉ cần hai collaborator, thường dùng hai mock riêng.
2. **Kiểu chính và interface phụ có tương thích không?** Xem final, sealed, method signatures và mock maker.
3. **Test có cần cast không?** Đảm bảo cast dựa trên cấu hình/runtime type đã kiểm soát; tránh cast mù trong production.
4. **Stubbing có đủ rõ không?** Mỗi method thuộc interface nào, test cần giá trị gì, có stub thừa không?
5. **Có đang giữ SUT thật không?** Mock dependency, không mock code nghiệp vụ cần kiểm tra.
6. **Có dùng chung lịch sử tương tác không?** Một mock nhiều interface vẫn là một mock; không reset/verifyNoMoreInteractions bừa bãi.
7. **Có thể dùng fake nhỏ thay vì rất nhiều stub không?** Hữu ích khi cần stateful behavior.
8. **Có thể tách interface/adapter tường minh trong production không?** Ưu tiên thiết kế dễ kiểm thử hơn cấu hình mocking phức tạp.
9. **Có ràng buộc theo Java/JVM không?** Class loaders, sealed types, module access, final type/mock maker có thể gây giới hạn.
10. **Test assert hợp đồng gì?** Đầu ra, ngoại lệ và tương tác quan trọng, không chỉ kiểu `instanceof`.

## 18. Tự kiểm tra kiến thức

**Câu 1.** `extraInterfaces(CorrelationCarrier.class)` có làm biến `CustomerDirectory directory` được gọi trực tiếp `directory.correlationId()` không?

**Đáp án:** Không. Kiểu khai báo của biến vẫn là `CustomerDirectory`. Object runtime hỗ trợ `CorrelationCarrier`, nên cần cast hoặc xem object qua tham chiếu của interface phụ.

**Câu 2.** Khi cast `CorrelationCarrier trace = (CorrelationCarrier) directory`, Mockito có tạo mock thứ hai không?

**Đáp án:** Không. Hai biến trỏ đến cùng một mock object, dùng chung stubbing và lịch sử tương tác.

**Câu 3.** Mock có interface phụ thì những default method hoặc nghiệp vụ thật của interface phụ có tự được triển khai không?

**Đáp án:** Không nên mặc định như vậy. Mock vẫn dùng default answer/stubbing theo cấu hình; thêm interface chủ yếu là bổ sung **khả năng tương thích kiểu**.

**Câu 4.** Muốn ghép hai interface `String status()` và `int status()` trên cùng object có luôn hợp lệ không?

**Đáp án:** Không. Chúng có chữ ký tham số giống nhau nhưng kiểu trả về không tương thích. Một class Java không thể thực hiện cả hai theo cách thông thường; tạo mock kiểu ghép có thể thất bại.

**Câu 5.** Vì Mockito 5 có thể mock final class, liệu `mock(FinalClient.class, withSettings().extraInterfaces(Extra.class))` luôn chạy?

**Đáp án:** Không. Mock final type thông thường không bảo đảm hỗ trợ bổ sung interface; khả năng phụ thuộc MockMaker và các giới hạn của việc biến đổi/generate class.

**Câu 6.** Khi service có hai constructor parameter `Repository` và `AuditPort`, có cần `extraInterfaces` để mock cả hai không?

**Đáp án:** Thường không. Tạo hai mock riêng, inject tường minh, dễ đọc và ít phụ thuộc vào một object giả đa vai trò hơn.

**Câu 7.** `verifyNoInteractions(directory)` có thể PASS nếu chỉ gọi `((CorrelationCarrier) directory).correlationId()` trước đó không?

**Đáp án:** Không. Vì đó vẫn là lời gọi trên cùng một mock. `verifyNoInteractions` không chỉ xem các phương thức của kiểu biến `directory`.

**Câu 8.** Khi nào dùng multi-interface mock hợp lý nhất?

**Đáp án:** Khi code legacy hoặc một hợp đồng thật sự đòi **cùng object** có hai hoặc nhiều vai trò, và test cần kiểm tra nhánh capability/identity ấy. Với thiết kế mới có hai dependency độc lập, thường ưu tiên interface và mock riêng.

### Ghi nhớ

- `withSettings().extraInterfaces(...)` thêm **interface cho mock instance ở runtime**, không đổi kiểu tĩnh của biến Java.
- Có thể stub/verify qua nhiều interface nhưng **vẫn chỉ có một mock**, một identity và lịch sử tương tác chung.
- `@Mock(extraInterfaces = {...})` là biến thể annotation; nó không tự tạo Spring bean, mock static hoặc mock constructor.
- Thêm interface **không sinh hành vi thật**, không vượt qua giới hạn kiểu Java và không bảo đảm hỗ trợ tổ hợp final/sealed/incompatible signatures.
- Dùng tính năng này khi **hợp đồng đa vai trò thực sự cần thiết**, nhất là legacy; với code mới, ưu tiên **constructor injection, hai mock độc lập hoặc adapter/fake rõ ràng**.
- Giữ SUT thật, assert kết quả và verify tương tác **vừa đủ**, tránh tạo test dễ vỡ mỗi khi refactor.
