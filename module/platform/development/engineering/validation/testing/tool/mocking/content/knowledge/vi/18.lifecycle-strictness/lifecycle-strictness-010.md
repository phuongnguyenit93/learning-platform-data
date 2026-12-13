# Đóng tài nguyên của spy, static mock và construction mock đúng phạm vi

Trong unit test Java, Mockito giúp thay thế dependency bằng test double để không phải gọi database, HTTP, message broker hay hệ thống bên ngoài. Tuy nhiên, **một mock không tự động đồng nghĩa với một tài nguyên cần đóng**, và **đóng phiên Mockito cũng không đồng nghĩa với đóng tài nguyên thật đang được một spy giữ**. Đặc biệt, `mockStatic(...)` và `mockConstruction(...)` mở ra các *phạm vi chặn lời gọi* phải được giải phóng để tránh làm ảnh hưởng đến test khác.

Ba câu hỏi cần trả lời trước khi viết teardown:

1. **Đối tượng nào đang sở hữu tài nguyên thật?** Ví dụ stream, socket, file, executor hay connection do đối tượng được spy sử dụng.
2. **Mockito đang mở phạm vi giả lập nào?** Ví dụ `MockedStatic<T>` hoặc `MockedConstruction<T>`.
3. **Ai có trách nhiệm đóng, khi nào?** Test tạo tài nguyên thì test thường phải quản lý vòng đời của nó; dùng `try-with-resources` để bảo đảm đóng cả khi xảy ra exception.

Đây là bài thuộc chương **Vòng đời và độ nghiêm ngặt** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ sử dụng JUnit 5, Mockito, `@Spy`, `MockitoAnnotations.openMocks`, `MockedStatic`, `MockedConstruction` và các assertion về hành vi quan sát được. Mục tiêu là cô lập dependency bằng mock/stub/fake/spy đúng chỗ, kiểm thử tương tác vừa đủ và giữ cho bộ test không rò rỉ trạng thái hay trở nên dễ vỡ khi refactor.

## 1. Phân biệt ba loại vòng đời

| Thứ cần quản lý | Được tạo như thế nào? | Khi nào đóng? | `close` làm gì? |
| --- | --- | --- | --- |
| **Tài nguyên thật của đối tượng spy** | Mở bởi constructor/factory của đối tượng thật, sau đó dùng `spy(real)` hoặc `@Spy` | Theo quyền sở hữu tài nguyên: kết thúc sử dụng hoặc teardown | Gọi `close()`/`shutdown()` theo API của đối tượng thật, tránh đóng hai lần |
| **Tài nguyên khởi tạo annotation Mockito** | `MockitoAnnotations.openMocks(this)` trả về `AutoCloseable` | Sau khi test sử dụng những mock được khởi tạo | Giải phóng trạng thái/tài nguyên quản lý annotation của Mockito; không mặc định đóng file/socket của spy |
| **Phạm vi static/constructor mock** | `Mockito.mockStatic(Type.class)` hoặc `Mockito.mockConstruction(Type.class)` | Ngay sau phần mã cần chặn lời gọi | Hủy đăng ký mock trong phạm vi đang hoạt động để lời gọi tiếp theo không còn bị chặn |

Một `mock(Foo.class)` thông thường **không cần** `mock.close()` chỉ vì nó là mock. Nếu kiểu `Foo` tự khai báo `AutoCloseable`, việc gọi `close()` trên mock có thể chỉ là một lời gọi được Mockito ghi nhận, không thực hiện cleanup thật trừ khi đã cấu hình khác.

Ngược lại:

- `spy(realResource)` có thể chạy `close()` **thật** nếu method chưa stub.
- `MockedStatic` và `MockedConstruction` là những **scope object** có `close()` riêng, phải đóng đúng hạn.
- `openMocks(this)` tạo một `AutoCloseable` **khác** với tài nguyên nghiệp vụ.

Các khái niệm này độc lập: đóng scope không tự đóng stream thật; đóng stream thật không tự hủy một static mock đang hoạt động.

```mermaid
flowchart TD
    A["Test tạo test double hoặc mở tài nguyên"] --> B{"Loại nào?"}
    B -- "mock/spy bình thường" --> C{"Có tài nguyên thật do test sở hữu?"}
    C -- "Có" --> D["Đóng theo contract của resource"]
    C -- "Không" --> E["Không cần close riêng cho mock"]
    B -- "openMocks(this)" --> F["Đóng AutoCloseable được trả về"]
    B -- "mockStatic / mockConstruction" --> G["Đóng scope bằng try-with-resources"]
    D --> H["Không lẫn cleanup thật với cleanup Mockito"]
    F --> H
    G --> H
```

## 2. Spy thường không có “phạm vi Mockito” phải close

Spy là một test double giữ hành vi thật cho những phương thức chưa được stub. Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

class EventBuffer {
    private final List<String> events = new ArrayList<>();

    void append(String event) {
        events.add(event);
    }

    int size() {
        return events.size();
    }
}
```

Test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;

class OrdinarySpyTest {
    @Test
    void keepsRealBehaviorWithoutSpecialMockitoScope() {
        EventBuffer buffer = spy(new EventBuffer());

        buffer.append("PAID");

        assertEquals(1, buffer.size());
    }
}
```

`EventBuffer` không sở hữu file, socket hay tài nguyên khác. Không có đối tượng `MockedStatic` hoặc `MockedConstruction` cần đóng. Vì thế test không cần thêm `Mockito.reset(buffer)` hay một lệnh `close` giả tạo.

**Không gọi `reset(spy)` để “dọn tài nguyên”.** `reset` chỉ thay đổi trạng thái stubbing và lịch sử tương tác của Mockito; nó không đóng file, connection hay tác vụ chạy nền. Reset quá thường xuyên còn có thể che việc fixture/test có vòng đời thiếu rõ ràng.

### Spy từ instance không phải proxy chuyển tiếp mọi lời gọi về instance gốc

`Mockito.spy(original)` tạo spy với trạng thái ban đầu của đối tượng đã có, chứ không mặc nhiên chuyển tiếp mọi lời gọi tới chính `original`. Với field là tham chiếu tới resource bên ngoài, **spy và original có thể chia sẻ resource ấy** dù hai đối tượng bao ngoài khác nhau.

Hệ quả: nếu mở resource qua `original`, rồi tạo `spy(original)`, việc đóng resource qua spy **có thể** đồng thời khiến original không sử dụng được resource đó nữa. Hãy xác định **một chủ sở hữu** và tránh gọi `close()` tùy tiện cả trên original lẫn spy.

## 3. Spy của đối tượng `AutoCloseable`: đóng tài nguyên thật

Giả sử một đối tượng thật sử dụng tài nguyên cần giải phóng. Để minh họa mà không mở kết nối ngoài, ta mô phỏng trạng thái đóng bằng `AtomicBoolean`:

```java
import java.util.concurrent.atomic.AtomicBoolean;

class CloseableReader implements AutoCloseable {
    private final AtomicBoolean closed;

    CloseableReader(AtomicBoolean closed) {
        this.closed = closed;
    }

    String read() {
        if (closed.get()) {
            throw new IllegalStateException("Reader already closed");
        }
        return "DATA";
    }

    @Override
    public void close() {
        closed.set(true);
    }
}
```

JUnit 5 test:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.spy;

class CloseableSpyTest {
    @Test
    void closesRealResourceOwnedBySpy() {
        AtomicBoolean closed = new AtomicBoolean(false);
        CloseableReader reader = spy(new CloseableReader(closed));

        try (CloseableReader resource = reader) {
            assertEquals("DATA", resource.read());
        } // Gọi close() của spy; method chưa stub thực thi thật.

        assertTrue(closed.get());
    }
}
```

Ở đây `try-with-resources` quản lý `CloseableReader` vì **chính đối tượng ấy thực thi `AutoCloseable`**, không phải vì mọi spy đều có một scope cần đóng. `close()` chạy logic thật của `CloseableReader` nên `closed` chuyển sang `true`.

Trong hệ thống thật, resource có thể là `InputStream`, `Socket`, `Connection` hoặc đối tượng chứa chúng. Cần tuân thủ hợp đồng đóng thực tế: nếu constructor chuyển quyền sở hữu resource cho đối tượng, đóng đối tượng; nếu resource do tầng khác quản lý, tránh đóng sai chủ sở hữu.

### Cẩn thận khi stub phương thức close của spy

```java
// Có thể vô tình làm rò rỉ tài nguyên nếu close() thật là cần thiết:
// doNothing().when(reader).close();
```

Sau khi stub như trên, gọi `reader.close()` vẫn là một lời gọi được Mockito ghi nhận, nhưng **không thực hiện logic đóng thật**. Do đó, `verify(reader).close()` không chứng minh tài nguyên đã được giải phóng. Với resource thật, hãy kiểm tra trạng thái hoặc tín hiệu đóng đáng tin cậy, không chỉ số lần gọi mock.

**Quy tắc:** nếu muốn kiểm tra phần logic của class nhưng không muốn mở tài nguyên bên ngoài, tốt hơn là mock dependency sở hữu I/O; đừng tạo spy của client thật rồi chỉ stub vài method trong khi còn các đường chạy thật khác.

## 4. `@Spy`, `MockitoExtension` và `openMocks`: ai đóng cái gì?

Mockito hỗ trợ annotation `@Spy`, `@Mock`, `@Captor` để khởi tạo test double. Có hai cách quản lý phổ biến trong JUnit 5.

### Cách A: `MockitoExtension` quản lý annotation

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(MockitoExtension.class)
class AnnotationSpyTest {
    @Spy
    EventBuffer buffer = new EventBuffer();

    @Test
    void usesAnnotatedSpy() {
        buffer.append("CREATED");
        assertEquals(1, buffer.size());
    }
}
```

Extension quản lý vòng đời khởi tạo annotation. Nếu `buffer` chỉ chứa danh sách trong bộ nhớ, không có resource domain phải đóng.

Nếu field `@Spy` bao quanh một object thật có `close()`, **extension không phải công cụ tự động đóng file/socket của object ấy theo hợp đồng domain**. SUT hoặc fixture cần có chính sách đóng riêng ở `@AfterEach`/`try-with-resources` tùy quyền sở hữu.

### Cách B: `MockitoAnnotations.openMocks(this)` và `AutoCloseable`

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Spy;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.MockitoAnnotations.openMocks;

class ManualAnnotationsSpyTest {
    @Spy
    EventBuffer buffer = new EventBuffer();

    private AutoCloseable annotationResources;

    @BeforeEach
    void setUp() {
        annotationResources = openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        if (annotationResources != null) {
            annotationResources.close();
        }
    }

    @Test
    void usesSpyAndReleasesAnnotationResources() {
        buffer.append("APPROVED");
        assertEquals(1, buffer.size());
    }
}
```

`openMocks(this)` trả `AutoCloseable`; gọi `close()` để hoàn tất tài nguyên mà cơ chế khởi tạo Mockito quản lý. Nếu spy của bạn có tài nguyên thật, **đóng riêng tài nguyên đó** theo hợp đồng của nó: đóng `annotationResources` không thay thế cho `resource.close()`.

**Không dùng đồng thời `MockitoExtension` và `openMocks(this)` để khởi tạo cùng annotation trong một test class.** Việc khởi tạo lặp có thể tạo mock/spy khác với tham chiếu đã tiêm vào SUT hoặc làm vòng đời teardown khó hiểu.

## 5. `MockedStatic<T>`: scope có thể đóng, không phải một mock vĩnh viễn

Mockito cung cấp `mockStatic(SomeType.class)` để chặn các lời gọi static method trong một **phạm vi có giới hạn**. Kết quả là `MockedStatic<SomeType>`, một đối tượng có thể đóng.

Trong bài thực hành, thay vì mock `System` hay một API lõi Java phức tạp, ta sử dụng lớp ứng dụng:

```java
import java.util.UUID;

final class TrackingCodes {
    private TrackingCodes() {}

    static String next() {
        return "TRK-" + UUID.randomUUID();
    }
}

final class ShipmentService {
    String createLabel() {
        return "LABEL:" + TrackingCodes.next();
    }
}
```

Nếu test muốn tạo mã tracking xác định mà không thay đổi clock/ID generator, có thể mock static method trong phạm vi test.

### Kiểm thử bằng `try-with-resources`

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

class ShipmentServiceStaticTest {
    @Test
    void staticMockIsClosedAtEndOfScope() {
        ShipmentService service = new ShipmentService();

        try (MockedStatic<TrackingCodes> codes =
                 mockStatic(TrackingCodes.class)) {
            codes.when(TrackingCodes::next).thenReturn("TRK-TEST");

            assertEquals("LABEL:TRK-TEST", service.createLabel());
            codes.verify(TrackingCodes::next);
        } // codes.close(): hủy đăng ký static mock trên thread hiện tại.

        // Ngoài scope, implementation thật lại hoạt động.
        assertTrue(service.createLabel().startsWith("LABEL:TRK-"));
    }
}
```

Giải thích theo thứ tự:

1. `mockStatic(TrackingCodes.class)` kích hoạt interception cho static method của `TrackingCodes` trong **thread đang tạo scope**.
2. `codes.when(TrackingCodes::next).thenReturn("TRK-TEST")` cấu hình giá trị thay thế.
3. Service chạy thật nhưng lời gọi static trong service nhận stub.
4. `codes.verify(TrackingCodes::next)` kiểm tra static invocation khi scope còn hoạt động.
5. Thoát `try-with-resources`, Java tự gọi `codes.close()` **kể cả khi thân khối ném exception**.
6. Sau khi scope được đóng, các lần gọi `TrackingCodes.next()` sau đó không còn bị scope này chặn.

**Không để `MockedStatic` mở xuyên nhiều test** hoặc lưu trong một field `static` dùng chung. Nếu bỏ `close()`, mock có thể tiếp tục ảnh hưởng đến các test kế tiếp chạy trên cùng thread của test runner, tạo lỗi phụ thuộc thứ tự chạy.

### `MockedStatic` không phải mock của mọi thread

Trong Mockito inline mocking, phạm vi static mock gắn với **thread tạo scope**. Không nên giả định scope được truyền sang thread executor, `CompletableFuture.supplyAsync(...)` hay worker thread khác.

Nếu SUT gọi `TrackingCodes.next()` từ một thread khác, test dùng `mockStatic` trên thread JUnit có thể không chặn được lời gọi đó. Với xử lý bất đồng bộ, thiết kế tốt hơn thường là tiêm `TrackingCodeGenerator`/`Supplier<String>` vào SUT, hoặc kiểm soát executor một cách rõ ràng.

## 6. Đóng static mock ngay cả khi test gặp exception

Một lý do đặc biệt để dùng `try-with-resources` là **exception safety**:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

class StaticScopeExceptionTest {
    @Test
    void restoresStaticBehaviorAfterFailureInsideScope() {
        assertThrows(IllegalStateException.class, () -> {
            try (MockedStatic<TrackingCodes> codes =
                     mockStatic(TrackingCodes.class)) {
                codes.when(TrackingCodes::next).thenReturn("TRK-TEMP");
                throw new IllegalStateException("Simulated failure");
            }
        });

        assertTrue(TrackingCodes.next().startsWith("TRK-"));
    }
}
```

Trong test trên, `IllegalStateException` được tạo có chủ ý; việc thoát khối `try` vẫn kích hoạt `close()`, rồi assertion cuối kiểm tra implementation thật được khôi phục.

Đây là cơ chế của Java `AutoCloseable`: nếu thân `try` và `close()` đều ném lỗi, exception khi đóng được xử lý theo quy tắc suppressed exception của `try-with-resources`. Với unit test, không nên nuốt lỗi cleanup một cách im lặng.

### Vì sao không nên viết `mockStatic(...)` không kèm scope?

```java
// Dễ làm rò rỉ static mock nếu có exception hoặc return sớm:
// MockedStatic<TrackingCodes> codes = mockStatic(TrackingCodes.class);
// codes.when(TrackingCodes::next).thenReturn("TRK-TEMP");
// ... quên codes.close();
```

Nếu không thể dùng `try-with-resources`, ít nhất phải dùng `try/finally`:

```java
MockedStatic<TrackingCodes> codes = mockStatic(TrackingCodes.class);
try {
    codes.when(TrackingCodes::next).thenReturn("TRK-TEMP");
    // Thực thi hành vi cần kiểm tra.
} finally {
    codes.close();
}
```

Tuy nhiên, `try-with-resources` ngắn hơn, thể hiện sở hữu tài nguyên rõ hơn và giảm nguy cơ quên đóng khi test thay đổi.

## 7. `MockedConstruction<T>`: chỉ chặn `new` trong scope

Khi mã ứng dụng tự gọi `new SomeClient(...)` bên trong method, đôi khi người viết test muốn chặn việc tạo đối tượng để không thực thi logic kết nối thật. Mockito có `mockConstruction(Type.class)`, trả về `MockedConstruction<Type>` và cũng cần được đóng.

Ví dụ mã ứng dụng:

```java
class ExternalSender {
    private final String endpoint;

    ExternalSender(String endpoint) {
        this.endpoint = endpoint;
    }

    String send(String payload) {
        return endpoint + ":" + payload;
    }
}

final class DispatchService {
    String dispatch(String payload) {
        ExternalSender client = new ExternalSender("gateway.local");
        return client.send(payload);
    }
}
```

Để học về construction mocking, giả sử test không muốn dùng hành vi thật của `ExternalSender`:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class DispatchConstructionTest {
    @Test
    void interceptsOnlyConstructorsWithinScope() {
        DispatchService service = new DispatchService();

        try (MockedConstruction<ExternalSender> senders =
                 mockConstruction(ExternalSender.class,
                     (mock, context) -> {
                         assertEquals(
                             "gateway.local",
                             context.arguments().get(0)
                         );
                         when(mock.send("PAYLOAD")).thenReturn("ACK");
                     })) {
            assertEquals("ACK", service.dispatch("PAYLOAD"));

            assertEquals(1, senders.constructed().size());
            verify(senders.constructed().get(0)).send("PAYLOAD");
        } // senders.close(): ngừng intercept construction của ExternalSender.

        // Sau khi đóng scope, new ExternalSender(...) chạy bình thường.
        assertEquals("gateway.local:PAYLOAD",
                     service.dispatch("PAYLOAD"));
    }
}
```

**Các điểm kỹ thuật quan trọng:**

1. `mockConstruction(ExternalSender.class, initializer)` chặn các lần `new ExternalSender(...)` **được thực hiện trên thread tạo scope** trong khi scope còn hiệu lực.
2. `initializer` nhận mock mới và `context` mô tả lần construction; `context.arguments()` giúp xem đối số truyền vào constructor.
3. Với construction mock thông thường, **body constructor thật không chạy** cho các instance bị chặn; Mockito tạo một mock thay thế.
4. `senders.constructed()` là danh sách mock được tạo bởi những lần construction bị chặn **trong scope ấy**.
5. `senders.close()` kết thúc interception đối với các lần `new` tiếp theo, nhưng **không biến những mock đã được tạo trong scope thành đối tượng thật**.

Không nên đánh đồng “đã gọi `new`” với “đã mở kết nối thật” khi construction mocking đang hoạt động. Chính mục đích của test double này là ngăn việc tạo tài nguyên thật trong đường code được chặn.

### Có thể kiểm tra nhiều lần xây dựng

```java
try (MockedConstruction<ExternalSender> senders =
         mockConstruction(ExternalSender.class,
             (mock, context) ->
                 when(mock.send("PING")).thenReturn("PONG"))) {

    DispatchService service = new DispatchService();
    // Nếu service tạo mới client hai lần, hai mock được ghi nhận.
    service.dispatch("PING");
    service.dispatch("PING");

    assertEquals(2, senders.constructed().size());
}
```

Đây là ví dụ độc lập có các import `MockedConstruction`, `mockConstruction`, `when`, `assertEquals` từ test ở trên. Hãy xác minh số lần construction **chỉ khi số lần khởi tạo là yêu cầu thực sự**. Nếu service đổi sang tái sử dụng client mà hợp đồng bên ngoài vẫn đúng, test gắn với số lần gọi `new` sẽ dễ vỡ.

## 8. Construction mock không sở hữu tài nguyên thật của đối tượng

`MockedConstruction` quản lý **phạm vi intercept constructor**, không phải đối tượng quản lý tài nguyên của một client thật. Khi scope mở, những instance bị intercept là mock; nếu class thật có constructor mở socket, socket đó thường **không được mở** bởi những lần construction đã bị mock.

Vì vậy:

- Đóng `MockedConstruction` giải phóng **interception**, không phải đóng một client thật được tạo **trước scope**.
- Những object được tạo **trước khi scope mở** giữ nguyên loại và hành vi thực; chúng không bị chuyển thành mock.
- Những mock được tạo **trong scope** vẫn là mock dù scope đã đóng. Không dựa vào close của scope để gọi `close()` nghiệp vụ cho từng object ấy.
- Những object tạo **sau khi đóng scope** lại tuân theo việc khởi tạo thông thường.

Nếu hệ thống có resource thật cần đóng, chủ sở hữu của resource ấy vẫn phải gọi `close()`/`shutdown()` theo lifecycle của ứng dụng. Construction mocking không thay thế trách nhiệm thiết kế đó.

### Khi nào nên thay construction mock bằng factory injection?

Để test bền vững hơn khi refactor, thay vì bắt Mockito chặn `new ExternalSender(...)`, có thể tiêm một factory:

```java
interface Sender {
    String send(String payload);
}

interface SenderFactory {
    Sender open(String endpoint);
}

final class InjectableDispatchService {
    private final SenderFactory factory;

    InjectableDispatchService(SenderFactory factory) {
        this.factory = factory;
    }

    String dispatch(String payload) {
        return factory.open("gateway.local").send(payload);
    }
}
```

JUnit 5 test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class InjectableDispatchTest {
    @Test
    void usesInjectedFactoryInsteadOfConstructorMock() {
        SenderFactory factory = mock(SenderFactory.class);
        Sender sender = mock(Sender.class);
        when(factory.open("gateway.local")).thenReturn(sender);
        when(sender.send("PAYLOAD")).thenReturn("ACK");

        InjectableDispatchService service =
            new InjectableDispatchService(factory);

        assertEquals("ACK", service.dispatch("PAYLOAD"));
    }
}
```

Kiểm thử bằng mock dependency này tập trung vào **hợp đồng của service** hơn là thao tác `new`, và không cần mở construction mocking scope. Trong ứng dụng có nhiều service, cách tiêm dependency giúp tạo test cô lập, dễ bảo trì và tránh chặn những constructor ngoài dự kiến.

## 9. Phạm vi theo thread, test song song và tác vụ bất đồng bộ

Trong Mockito, scoped static mocking và construction mocking được thiết kế để ảnh hưởng tới **thread tạo scope**. Test không được giả định rằng scope sẽ tự động áp dụng cho tất cả thread trong JVM.

Giả sử:

```java
try (MockedStatic<TrackingCodes> codes =
         mockStatic(TrackingCodes.class)) {
    codes.when(TrackingCodes::next).thenReturn("TRK-TEST");

    // Nếu SUT dùng CompletableFuture.supplyAsync(...) hoặc executor khác,
    // đừng giả định thread đó sẽ nhìn thấy static mock này.
}
```

Một số hướng kiểm thử đáng tin cậy hơn:

- **Tiêm dependency có thể mock**: ví dụ `TrackingCodeGenerator.next()` thay cho static call trong logic quan trọng.
- **Tiêm executor** và sử dụng direct executor/test scheduler nếu hợp đồng cho phép kiểm soát thứ tự thực thi.
- **Quan sát completion** bằng `CompletableFuture`/callback thay vì ngủ cố định rồi đoán kết quả.
- **Không chia sẻ scoped mock** giữa những test khác thread, và không giữ scope mở khi giao tác vụ cho thread khác với kỳ vọng mock vẫn hiệu lực.
- **Đóng scope trên thread đã tạo nó**. Không gửi đối tượng `MockedStatic`/`MockedConstruction` qua thread khác để đóng hoặc dùng tùy tiện.

Nếu test runner tái sử dụng thread để chạy nhiều test, một scope không được đóng có thể làm kết quả test sau phụ thuộc vào thứ tự. Việc test “chỉ lỗi khi chạy cả suite” là dấu hiệu đáng xem xét các tài nguyên static/constructor mock rò rỉ.

### Không mở hai mock static cùng một kiểu trên cùng thread

Trong khi một `MockedStatic<TrackingCodes>` vẫn active trên thread, thử mở thêm một scope cho **chính kiểu `TrackingCodes`** có thể gây lỗi đăng ký mock đã tồn tại:

```java
try (MockedStatic<TrackingCodes> first =
         mockStatic(TrackingCodes.class)) {
    // Không mở thêm mockStatic(TrackingCodes.class) trên cùng thread ở đây.
}
```

Thay vì lồng hai static mock cùng kiểu, hãy **tái cấu hình trên cùng đối tượng `first`** khi kịch bản cần, hoặc tách từng kịch bản thành test độc lập với scope riêng.

## 10. `@BeforeEach` và `@AfterEach` khi scope dài hơn một block

`try-with-resources` ngay trong method test vẫn là lựa chọn nên ưu tiên. Nhưng có trường hợp nhiều callback của một test cần cùng scoped mock, nên khởi tạo ở `@BeforeEach` và đóng ở `@AfterEach`.

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class StaticScopeLifecycleTest {
    private MockedStatic<TrackingCodes> codes;

    @BeforeEach
    void setUp() {
        codes = mockStatic(TrackingCodes.class);
        codes.when(TrackingCodes::next).thenReturn("TRK-TEST");
    }

    @AfterEach
    void tearDown() {
        if (codes != null) {
            codes.close();
        }
    }

    @Test
    void usesStaticMockForThisTestOnly() {
        assertEquals("LABEL:TRK-TEST",
                     new ShipmentService().createLabel());
    }
}
```

JUnit Jupiter chạy `@AfterEach` sau mỗi test trong điều kiện thông thường, kể cả khi test body thất bại. Mỗi test có field scope riêng theo lifecycle instance mặc định của JUnit 5. Tuy nhiên:

- Nếu `@BeforeEach` **tạo nhiều scope** rồi lỗi giữa chừng, phải bảo đảm những scope đã mở được đóng (dùng `try/finally` hoặc tài nguyên theo từng bước).
- Nếu test bật lifecycle `PER_CLASS` hoặc các thiết lập chạy song song phức tạp, không nên chia sẻ cùng field mock tĩnh giữa các test chạy đồng thời.
- Một scope chỉ cần cho một phần nhỏ của test thì hãy tạo bằng `try-with-resources` trong phần đó để giới hạn tác động.

### Khi cần cả static và construction mock

Nếu một test cần hai scope, có thể khai báo nhiều tài nguyên trong cùng khối:

```java
try (
    MockedStatic<TrackingCodes> codes =
        mockStatic(TrackingCodes.class);
    MockedConstruction<ExternalSender> senders =
        mockConstruction(ExternalSender.class)
) {
    // Chỉ logic cần cả hai loại interception được chạy ở đây.
}
```

Java đóng các tài nguyên theo **thứ tự ngược với lúc khai báo**: `senders.close()` trước, rồi `codes.close()`. Điều này đúng cả khi có exception trong body; không cần tự sắp xếp hai lệnh đóng trong `finally`.

Nếu scope thứ hai thất bại ngay lúc khởi tạo, `try-with-resources` vẫn đóng tài nguyên thứ nhất đã được khởi tạo thành công.

## 11. Sai lầm thường gặp khi teardown Mockito

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `mockStatic(...)` nhưng không đóng | Mock rò rỉ trên thread, làm test sau nhìn thấy hành vi giả | `try (MockedStatic<T> ...)` |
| Gọi `mockConstruction(...)` nhưng không đóng | Các lệnh `new` tiếp theo có thể bị chặn không mong muốn | `try (MockedConstruction<T> ...)` |
| Tưởng `Mockito.reset(mock)` thay cho `close()` | Chỉ xóa stubbing/invocation, không hủy scope hay đóng I/O | Đóng đúng đối tượng sở hữu scope/resource |
| Tưởng `openMocks(this).close()` đóng luôn resource của `@Spy` | File/socket thật có thể vẫn mở | Đóng resource thật theo quyền sở hữu |
| Gọi `doNothing().when(spy).close()` rồi tin đã cleanup | Method đóng thật không chạy | Không stub close nếu cleanup thật cần thiết; xác minh trạng thái |
| Đóng cùng tài nguyên thật qua cả original và spy | Double-close hoặc hành vi không xác định | Quy định một chủ sở hữu, chỉ một nơi teardown |
| Mở scope trong `@BeforeAll` rồi để xuyên suite | Thay đổi ngữ nghĩa nhiều test, dễ xung đột/parallel | Scope tối thiểu theo từng test |
| Đưa `MockedStatic` sang thread executor | Thread khác không thuộc scope như mong đợi | Tiêm dependency/executor; dùng scope trên thread tạo |
| Mở static mock cùng kiểu hai lần khi lần đầu chưa đóng | Lỗi đăng ký mock đang hoạt động | Dùng một scope, tách test |
| Tưởng đóng construction scope làm mock biến thành object thật | Các object đã tạo vẫn là mock | Đóng scope chỉ ảnh hưởng các `new` tiếp theo |
| Dùng construction mock cho mọi lần `new` | Test khóa chặt cấu trúc nội bộ của SUT | Ưu tiên factory/constructor injection |
| Dựa vào `verify(...).close()` để chứng minh giải phóng file | Verify chỉ quan sát lời gọi | Kiểm tra trạng thái/tín hiệu đóng thật khi đó là hợp đồng |

## 12. Không nhầm tài nguyên test với chính sách `STRICT_STUBS`

Chương này còn nói tới độ nghiêm ngặt của stubbing. Tuy nhiên, **strictness và cleanup là hai mối quan tâm khác nhau**:

- `STRICT_STUBS` giúp tìm stub thừa hoặc khả năng sai đối số, thường được kiểm tra khi phiên Mockito kết thúc.
- `MockitoSession.finishMocking()` hoàn tất phiên và thực hiện những kiểm tra thích hợp; nó không thay `close()` của static/constructor scope hay tài nguyên domain.
- `MockitoExtension` quản lý vòng đời mock annotation và strictness cho từng test; nó **không mặc nhiên** đóng mọi scope `mockStatic` do code test tự tạo.
- `lenient()` nới lỏng một số kiểm tra stub, **không** làm scoped mock tự đóng hoặc sửa một resource leak.

Ví dụ có `MockitoExtension` vẫn phải đóng scoped static mock tạo thủ công:

```java
@ExtendWith(MockitoExtension.class)
class MixedLifecycleTest {
    @Mock
    TrackingCodeGenerator generator;

    @Test
    void keepsStaticScopeLocal() {
        when(generator.next()).thenReturn("TRK-DI");
        assertEquals("LABEL:TRK-DI",
                     new TestableShipmentService(generator).createLabel());

        try (MockedStatic<TrackingCodes> codes =
                 mockStatic(TrackingCodes.class)) {
            codes.when(TrackingCodes::next).thenReturn("TRK-TEST");

            assertEquals("LABEL:TRK-TEST",
                         new ShipmentService().createLabel());
        }
    }
}
```

`TrackingCodeGenerator` và `TestableShipmentService` là hai kiểu đã được trình bày ở phần thiết kế thay thế phía dưới. Trong test này, `@Mock` tạo dependency thông thường cho `TestableShipmentService`; còn `MockedStatic` chặn lời gọi static của một service khác trong phạm vi khối `try`. Hai cơ chế có vòng đời khác nhau, dù được sử dụng trong cùng một test class. Các import cho `@ExtendWith`, `MockitoExtension`, `@Mock`, `MockedStatic`, `mockStatic`, `when` và `assertEquals` sử dụng như các ví dụ trước.

Một test có teardown đúng nhưng logic sai vẫn thất bại assertion; một test có assertion đúng nhưng leak static mock vẫn có thể làm hỏng test khác. Cần cả **kết quả đúng** và **vòng đời sạch**.

## 13. Thiết kế thay thế: tiêm dependency thay vì mock static

Khi có thể thay đổi mã sản xuất, nên tránh việc service gọi trực tiếp static method làm nguồn giá trị biến thiên. Ví dụ:

```java
interface TrackingCodeGenerator {
    String next();
}

final class TestableShipmentService {
    private final TrackingCodeGenerator codes;

    TestableShipmentService(TrackingCodeGenerator codes) {
        this.codes = codes;
    }

    String createLabel() {
        return "LABEL:" + codes.next();
    }
}
```

Test dùng mock thông thường:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class TestableShipmentServiceTest {
    @Test
    void buildsLabelWithoutStaticMock() {
        TrackingCodeGenerator generator =
            mock(TrackingCodeGenerator.class);
        when(generator.next()).thenReturn("TRK-TEST");

        TestableShipmentService service =
            new TestableShipmentService(generator);

        assertEquals("LABEL:TRK-TEST", service.createLabel());
    }
}
```

Test này không cần `MockedStatic`, không phụ thuộc thread-local interception và chỉ kiểm tra kết quả nghiệp vụ. Nó cũng cho phép mở rộng sang fake generator tuần tự hoặc spy nhẹ nếu thật sự cần.

**Khi nào vẫn dùng static/constructor mocking?** Khi đang làm việc với legacy code, API không thể tiêm phụ thuộc, hoặc cần cô lập đúng một lời gọi khó thay đổi trong ngắn hạn. Khi đó hãy dùng **scope nhỏ nhất** và chỉ verify những tương tác quan trọng, tránh biến công cụ thành mặc định cho mọi test.

## 14. Thực hành chẩn đoán và sửa lỗi vòng đời

### Tình huống A — static mock rò rỉ

```java
// Thiết kế dễ lỗi:
MockedStatic<TrackingCodes> codes = mockStatic(TrackingCodes.class);
codes.when(TrackingCodes::next).thenReturn("TRK-TEST");
assertEquals("LABEL:TRK-TEST",
             new ShipmentService().createLabel());
// Không đóng scope.
```

**Câu hỏi:** Nếu test tiếp theo cùng thread gọi `TrackingCodes.next()` thì điều gì có thể xảy ra?

**Trả lời:** scope vẫn có thể chặn lời gọi và trả `"TRK-TEST"` thay cho giá trị thật. Sửa bằng `try-with-resources` để bảo đảm `close()`.

### Tình huống B — construction mock mở quá rộng

Một test mở `mockConstruction(ExternalSender.class)` từ `@BeforeAll` rồi chạy nhiều test, trong đó có test cần một `ExternalSender` thật.

**Câu hỏi:** Vì sao cách này sai?

**Trả lời:** những lần `new ExternalSender(...)` trên thread có scope còn hiệu lực sẽ bị chặn kể cả khi không liên quan kịch bản. Phạm vi nên giới hạn trong test cụ thể; nếu cần tạo client thật và mock lẫn nhau, thiết kế factory injection thường rõ hơn.

### Tình huống C — spy đóng giả

```java
// Nếu close() thật giải phóng kết nối, đây là một cấu hình nguy hiểm:
doNothing().when(resourceSpy).close();
resourceSpy.close();
verify(resourceSpy).close();
```

**Câu hỏi:** `verify` có chứng minh kết nối đã đóng không?

**Trả lời:** Không. Nó chỉ xác nhận `close()` được gọi; `doNothing` ngăn body thật. Cần bỏ stub gây ngăn cleanup hoặc kiểm tra resource thật theo hợp đồng.

### Tình huống D — test dùng executor

SUT dùng `CompletableFuture.supplyAsync(TrackingCodes::next)`. Test mở `MockedStatic<TrackingCodes>` ở thread JUnit rồi assert luôn nhận `"TRK-TEST"`.

**Câu hỏi:** Vì sao không đáng tin cậy?

**Trả lời:** static mock là thread-scoped và không tự truyền sang worker thread. Nên tiêm nguồn tạo ID hoặc executor có thể kiểm soát; tránh dựa vào may rủi của lịch thread.

### Tình huống E — tưởng close scope đóng resource thật

Một client thật được tạo trước khi scope `mockConstruction` mở. Sau khi test chạy xong, gọi `construction.close()`.

**Câu hỏi:** Điều gì vẫn cần thực hiện?

**Trả lời:** tài nguyên thật do client ban đầu sở hữu vẫn phải được đóng theo lifecycle của client. `MockedConstruction.close()` chỉ kết thúc việc chặn các lần xây dựng, không đóng đối tượng thật có trước đó.

## 15. Checklist đóng tài nguyên đúng phạm vi

1. **Tài nguyên thuộc ai?** Mock thường, spy giữ tài nguyên thật, annotation engine hay scoped mock?
2. **Scope đủ nhỏ chưa?** Ưu tiên `try-with-resources` ngay trong đoạn code cần mock static/constructor.
3. **Có đường exception không?** Cleanup phải diễn ra cả khi assertion, SUT hoặc stub ném lỗi.
4. **Có thread khác không?** Không giả định static/constructor interception theo scope JUnit sẽ tự hoạt động trên worker thread.
5. **Có khởi tạo nhiều scope cùng kiểu không?** Tránh trùng đăng ký mock trên cùng thread.
6. **Có resource thật trong spy không?** Nếu có, phân định original/spy ai sở hữu và gọi đúng `close` của resource thật.
7. **Có bỏ quên `AutoCloseable` từ `openMocks(this)` không?** Đóng nó khi dùng cách quản lý annotation thủ công.
8. **Có vừa dùng `MockitoExtension` vừa `openMocks` không?** Chọn một cơ chế khởi tạo annotation.
9. **Có lạm dụng `reset`/`lenient` để “dọn dẹp” không?** Chúng không phải API đóng phạm vi hoặc đóng I/O.
10. **Có cần construction/static mocking thật không?** Cân nhắc factory/constructor injection và mock dependency thông thường.
11. **Sau khi scope đóng, lời gọi có trở lại bình thường không?** Khi cần, kiểm tra với một lời gọi an toàn ngoài scope.
12. **Test có bền khi refactor?** Không verify số lần `new` hoặc helper static chỉ vì cấu trúc hiện tại như vậy.

### Câu hỏi tự kiểm tra

**Câu 1.** `spy(new CloseableReader(...))` có tự tạo một `MockedStatic` cần đóng không?

**Trả lời:** Không. Spy thường không có scoped interception như `mockStatic`; nếu `CloseableReader` sở hữu resource thật, đóng theo `AutoCloseable`/contract của class.

**Câu 2.** Đóng `AutoCloseable` do `MockitoAnnotations.openMocks(this)` trả về có tự đóng socket của spy không?

**Trả lời:** Không nên giả định. Nó giải phóng tài nguyên quản lý annotation; socket của object thật cần được đóng theo chủ sở hữu.

**Câu 3.** Vì sao `try (MockedStatic<T> m = mockStatic(T.class))` tốt hơn mở scope rồi đóng bằng câu lệnh cuối test?

**Trả lời:** Java tự đóng scope khi thoát khối, kể cả có exception hoặc early return; giảm nguy cơ rò rỉ sang test khác cùng thread.

**Câu 4.** `MockedConstruction.close()` có biến mock đã được tạo trong scope thành đối tượng thật không?

**Trả lời:** Không. Nó dừng interception cho các lần `new` tiếp theo. Các mock đã được tạo vẫn là mock.

**Câu 5.** Có thể tạo static mock ở thread test rồi mong lời gọi trong `CompletableFuture.supplyAsync` tự nhìn thấy stub không?

**Trả lời:** Không. Scoped static mocking chỉ áp dụng cho thread tạo scope; nên tiêm dependency hoặc điều khiển executor phù hợp.

**Câu 6.** MockitoExtension đã quản lý mock annotation thì có tự đóng `MockedStatic` do code trong `@Test` tạo bằng `mockStatic(...)` không?

**Trả lời:** Không mặc nhiên. Scope do test tự tạo phải được đóng bằng `try-with-resources` hoặc teardown rõ ràng.

**Ghi nhớ:** **Spy** có thể giữ *tài nguyên thật* và cần đóng theo hợp đồng của đối tượng; `MockitoAnnotations.openMocks` có *AutoCloseable riêng* cho annotation; `MockedStatic` và `MockedConstruction` có *scope cần đóng* để chặn lời gọi đúng lúc rồi trả hệ thống về trạng thái bình thường. Dùng `try-with-resources`, không chia sẻ scope qua thread, không dùng `reset` thay `close`, và ưu tiên tiêm dependency khi có thể. Kiểm thử đúng hành vi lẫn đúng vòng đời giúp unit test Mockito cô lập phụ thuộc tốt mà không làm nhiễm các test khác.
