# NotAMockException và NullInsteadOfMockException

## 1. Hai ngoại lệ dễ gặp khi Mockito nhận sai đối tượng

Khi dùng Mockito để cô lập phụ thuộc trong unit test Java, ta thường gọi:

~~~java
when(gateway.charge("ORD-1", 150_000L))
    .thenReturn(new Receipt("ORD-1", true));

Receipt result = service.pay("ORD-1", 150_000L);

assertTrue(result.accepted());
verify(gateway).charge("ORD-1", 150_000L);
~~~

Các phương thức như `verify(...)`, `reset(...)` hoặc một số API quản lý mock của Mockito yêu cầu **đối tượng đích phải là mock hoặc spy do Mockito quản lý**. Nếu truyền nhầm một object Java thật, Mockito có thể ném `NotAMockException`. Nếu truyền `null` đến một API yêu cầu mock, trường hợp thường gặp với `verify(null)` là `NullInsteadOfMockException`.

Hai lỗi này thường xuất hiện **trong mã kiểm thử hoặc khởi tạo test fixture**, chứ không nhất thiết chỉ ra bug trong nghiệp vụ. Nguyên nhân thực sự có thể là:

- Test đang `verify` **service thật** thay vì mock dependency.
- Trường `@Mock` chưa được khởi tạo do thiếu `MockitoExtension` hoặc `MockitoAnnotations.openMocks(...)`.
- Test truyền vào `verify(...)` **kết quả của một lời gọi method**, thay vì bản thân mock.
- Service nhận một instance khác với mock được test chuẩn bị.
- Test dùng sai annotation/import hoặc trộn cách khởi tạo mock của nhiều framework.

Trong chương **Chẩn đoán lỗi** của module thực hành **test double và Mockito**, bài này hướng dẫn phân biệt chính xác `NotAMockException` với `NullInsteadOfMockException`, tái hiện lỗi trong ví dụ JUnit 5 và Java 17, tìm nguồn gốc của tham chiếu bị truyền sai, và sửa test mà không làm nó dễ vỡ khi refactor.

**Mấu chốt:** khi thấy lỗi từ `verify(target)`, trước tiên hãy hỏi **“`target` là object nào, có bị `null` không và có thực sự do Mockito tạo không?”**. Đừng vội thêm `any()` hoặc `lenient()` vì hai công cụ đó không sửa được việc truyền sai đối tượng.

## 2. Phân biệt theo đối tượng truyền vào Mockito

| Tình huống | Đối tượng được truyền vào `verify` | Lỗi điển hình | Nguyên nhân cần xem |
| --- | --- | --- | --- |
| `verify(new RealGateway())` | Object Java thật, không phải Mockito mock. | `NotAMockException`. | Verify nhầm object thật; cần mock collaborator hoặc assert hành vi thật. |
| `verify(service)` với service do `new` hay `@InjectMocks` tạo | SUT thật (*system under test*), không phải mock. | `NotAMockException`. | Không nên verify chính service; test kết quả của nó. |
| `verify(fakeRepository)` với fake in-memory tự viết | Fake có state thật nhưng không do Mockito tạo. | `NotAMockException`. | Fake thường cần assert state, không phải Mockito verify. |
| `verify(spyInstance)` | Mockito spy. | **Hợp lệ** khi spy được tạo qua Mockito. | Spy cũng là mock theo cơ chế Mockito. |
| `verify(mockInstance)` | Mockito mock hợp lệ. | Không phải hai lỗi này; có thể gặp lỗi verification khác. | Nếu không có invocation, xem instance/đối số/thời điểm. |
| `verify((Gateway) null)` | Tham chiếu `null`. | `NullInsteadOfMockException`. | Mock field chưa khởi tạo, biến bị gán null hoặc lời gọi trả null. |
| `verify(gateway.method())` | Giá trị **trả về** của method, không phải `gateway`. | Có thể là `NullInsteadOfMockException` nếu trả `null`, hoặc `NotAMockException` nếu trả object thật. | Sai vị trí dấu ngoặc và object đích. |

**Không đánh đồng hai lỗi** chỉ vì đều xảy ra tại dòng `verify(...)`:

~~~text
                    verify(reference)
                            |
                reference == null ?
                    /           \
                  CÓ           KHÔNG
                   |             |
       NullInsteadOfMockException |
                                 v
                 Mockito quản lý reference?
                         /           \
                       CÓ           KHÔNG
                        |             |
                 Verify hợp lệ   NotAMockException
                        |
                        v
            Có invocation phù hợp không?
                /                   \
               CÓ                 KHÔNG
               |                    |
            Thành công         Lỗi verification
                           (ví dụ WantedButNotInvoked)
~~~

Sơ đồ trên là **quy trình chẩn đoán cho trường hợp `verify(reference)` thông thường**, không phải danh sách chính thức mọi exception có thể phát sinh từ tất cả API Mockito. Ví dụ, một lời gọi `when(real.method())` sai cách thường được báo dưới dạng `MissingMethodInvocationException`, chứ không nhất thiết là `NotAMockException`.

## 3. `NotAMockException`: truyền object thật vào API yêu cầu mock

### 3.1. Một ví dụ tối giản

~~~java
PaymentGateway realGateway = new LocalPaymentGateway();

verify(realGateway).charge("ORD-1", 150_000L);
~~~

Với `LocalPaymentGateway` là implementation Java thật, `verify(realGateway)` sẽ thất bại trước khi Mockito có thể kiểm tra lời gọi `charge(...)`. Lỗi không có nghĩa implementation của `charge` sai; đơn giản là **`realGateway` không phải Mockito mock**.

Một số thông báo lỗi của Mockito có thể diễn đạt đại ý “argument passed to verify is not a mock”. **Không nên viết test phụ thuộc chính xác vào toàn bộ chuỗi thông báo**, vì cú pháp và cách hiển thị có thể khác theo phiên bản Mockito.

### 3.2. Mô hình đúng: service thật, dependency giả

~~~java
PaymentGateway gateway = mock(PaymentGateway.class);
PaymentService service = new PaymentService(gateway);

when(gateway.charge("ORD-1", 150_000L))
    .thenReturn(new Receipt("ORD-1", true));

Receipt actual = service.pay("ORD-1", 150_000L);

assertEquals(new Receipt("ORD-1", true), actual);
verify(gateway).charge("ORD-1", 150_000L);
~~~

Ở đây `service` phải chạy **logic thật**. `gateway` mới là object Mockito dùng để cô lập hệ thống thanh toán bên ngoài, nhờ đó `verify(gateway)` là thao tác hợp lệ.

Không cần mock chính `PaymentService` chỉ để kiểm tra nó gọi một method nội bộ. Khi unit test phản hồi sai nghiệp vụ, hãy assert giá trị trả về, exception và tương tác quan trọng với dependency.

### 3.3. `@InjectMocks` không có nghĩa service là mock

Trong JUnit 5:

~~~java
@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {

    @Mock
    PaymentGateway gateway;

    @InjectMocks
    PaymentService service;

    // service là đối tượng ĐƯỢC KIỂM THỬ thật.
}
~~~

`@InjectMocks` yêu cầu Mockito cố tạo/inject những mock/spy thích hợp vào object đích. Nó **không** biến object đích thành mock hay spy. Do đó:

~~~java
// SAI nếu service chỉ được tạo bằng @InjectMocks:
verify(service).pay("ORD-1", 150_000L);

// ĐÚNG: assert kết quả từ service, verify collaborator.
verify(gateway).charge("ORD-1", 150_000L);
~~~

Nếu thực sự có lý do kiểm tra tương tác trên một phần implementation thật, có thể tạo **spy có chủ đích**. Nhưng spy vẫn cho phép phương thức thật chạy và đôi khi kéo theo I/O/side effect; nó không phải cách sửa mặc định cho mọi `NotAMockException`.

### 3.4. Fake cũng không phải Mockito mock

Một `InMemoryGateway` do test tự viết có thể là **fake**:

~~~java
final class FakeGateway implements PaymentGateway {
    private final List<String> calls = new ArrayList<>();

    public Receipt charge(String id, long amountCents) {
        calls.add(id);
        return new Receipt(id, true);
    }

    List<String> calledIds() {
        return List.copyOf(calls);
    }
}
~~~

Với fake này, kiểm tra `fake.calledIds()` hoặc trạng thái của fake là hợp lý. `verify(fake)` vẫn không hợp lệ trừ khi fake **được bọc bằng một Mockito spy**, và spy phải là **instance thực sự được truyền cho service**.

### 3.5. Cẩn thận với `verify(mock.method())`

Đây là lỗi cú pháp có tác động thực tế:

~~~java
// SAI: charge(...) được gọi trước để tính đối số
// cho verify(...).
verify(gateway.charge("ORD-1", 150_000L));
~~~

Java đánh giá `gateway.charge(...)` **trước**, rồi mới gọi `verify(...)` với **kết quả trả về**:

- Nếu kết quả là một `Receipt` thật, `verify(receipt)` là mục tiêu sai → thường `NotAMockException`.
- Nếu phương thức trên mock chưa được stub và trả `null`, `verify(null)` → `NullInsteadOfMockException`.
- Việc gọi `charge(...)` ở bên trong expression có thể còn tạo **thêm một invocation** trên gateway, làm test nhiễu lịch sử tương tác.

Sửa dấu ngoặc:

~~~java
// ĐÚNG: verify nhận chính Mockito mock.
verify(gateway).charge("ORD-1", 150_000L);
~~~

Mẹo rà soát: phương thức bạn muốn kiểm tra phải được viết **sau `verify(mock)`**, không nằm **trong đối số của `verify(...)`**.

## 4. `NullInsteadOfMockException`: tại sao tham chiếu mock là `null`?

### 4.1. Biến cục bộ chưa được khởi tạo

~~~java
PaymentGateway gateway = null;

verify(gateway).charge("ORD-1", 150_000L);
~~~

`verify(null)` không có mock instance để kiểm chứng, nên Mockito ném `NullInsteadOfMockException`. Đây là lỗi **tham chiếu null tại điểm verification**; không có lý do để thay đổi matcher `eq(...)` hay số lần gọi.

### 4.2. `@Mock` không tự khởi tạo chỉ vì có annotation

Đoạn sau **thiếu cơ chế xử lý annotation**:

~~~java
class BrokenPaymentTest {

    @Mock
    PaymentGateway gateway;

    @Test
    void testPayment() {
        verify(gateway).charge("ORD-1", 150_000L);
    }
}
~~~

Trong lớp test JUnit Jupiter thông thường, chỉ viết `@Mock` không tự bảo đảm Mockito khởi tạo field. Nếu không có `MockitoExtension` hoặc quá trình `openMocks(...)`, `gateway` vẫn là giá trị mặc định của field tham chiếu Java: **`null`**.

Sửa đơn giản nhất cho JUnit Jupiter:

~~~java
@ExtendWith(MockitoExtension.class)
class PaymentTest {

    @Mock
    PaymentGateway gateway;

    @Test
    void testPayment() {
        PaymentService service = new PaymentService(gateway);

        when(gateway.charge("ORD-1", 150_000L))
            .thenReturn(new Receipt("ORD-1", true));

        assertTrue(
            service.pay("ORD-1", 150_000L).accepted());

        verify(gateway).charge("ORD-1", 150_000L);
    }
}
~~~

**Đọc kỹ import**:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
~~~

`org.mockito.Mock` là annotation Mockito; `org.mockito.junit.jupiter.MockitoExtension` quản lý lifecycle cho JUnit Jupiter. `org.junit.Test` (JUnit 4) và `org.junit.jupiter.api.Test` (JUnit 5) không phải cùng annotation. Trộn `@RunWith(MockitoJUnitRunner.class)` của JUnit 4 với test dùng Jupiter mà không hiểu cách discovery/runner hoạt động cũng có thể làm fixture sai.

### 4.3. Khởi tạo thủ công bằng `MockitoAnnotations.openMocks(...)`

Khi không dùng extension, có thể chủ động mở phiên Mockito annotations:

~~~java
class ManualMockitoInitTest {
    @Mock
    PaymentGateway gateway;

    private AutoCloseable mocks;

    @BeforeEach
    void open() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void close() throws Exception {
        mocks.close();
    }

    @Test
    void hasMock() {
        assertNotNull(gateway);
        assertTrue(Mockito.mockingDetails(gateway).isMock());
    }
}
~~~

Đây là **phác thảo lớp test**; khi đưa vào dự án cần các import và định nghĩa `PaymentGateway`. Lưu ý giữ `AutoCloseable` và đóng ở `@AfterEach`, đặc biệt khi có scoped mock maker hoặc tài nguyên liên quan. **Chọn một cơ chế khởi tạo nhất quán**; không thường xuyên dùng cả `MockitoExtension` và `openMocks(this)` trên cùng một test instance vì có thể tạo/chèn mock nhiều lần, gây khó xác định instance.

### 4.4. Mock có thể tồn tại ở nơi khác nhưng field bạn verify vẫn null

Ví dụ:

~~~java
class Fixture {
    @Mock
    PaymentGateway gateway;
}

Fixture fixture = new Fixture();
// Test hiện tại chưa chạy openMocks(fixture).
verify(fixture.gateway).charge("ORD-1", 150_000L);
~~~

`MockitoExtension` xử lý mock annotations của **test instance được extension quản lý**, không tự động đi khởi tạo mọi object holder tùy ý mà test tạo ra. Một field `@Mock` bên trong helper class vẫn có thể null.

Nếu cần mock trong holder, hãy chủ động xử lý annotations cho đúng object, hoặc đơn giản hơn:

~~~java
PaymentGateway gateway = mock(PaymentGateway.class);
Fixture fixture = new Fixture();
fixture.gateway = gateway;
~~~

Đối với fixture phức tạp, constructor injection thường giúp tránh “field trông như mock nhưng thực ra null”.

## 5. Chẩn đoán từng bước mà không che mất lỗi gốc

Khi một test báo một trong hai exception này, hãy kiểm tra theo thứ tự:

### Bước 1: Xác định chính xác API và biểu thức đối số

Tìm dòng như:

~~~java
verify(target).method();
verifyNoInteractions(target);
reset(target);
~~~

Sau đó phân tích `target`: đó là một biến mock, service thật, kết quả trả về của method hay một field lấy từ fixture? **Đừng chỉ đọc tên biến**; hãy lần theo object được gán vào biến.

### Bước 2: Kiểm tra `null` trước

~~~java
assertNotNull(gateway, "Gateway mock chưa được khởi tạo");
~~~

Nếu assertion này thất bại, tìm cách tạo mock:

- Có `@ExtendWith(MockitoExtension.class)` không?
- Test đang dùng JUnit Jupiter hay JUnit 4?
- Có `@Mock` đúng import của Mockito không?
- Nếu dùng `openMocks(...)`, đã gọi đúng **instance chứa annotation** chưa?
- Test có gán `null` vào field sau setup, hoặc dùng một holder mới chưa khởi tạo không?

**Không cố gọi `verify` với null để tìm hiểu null đến từ đâu**. Hãy kiểm tra fixture ở điểm tạo/gán.

### Bước 3: Nếu không null, phân loại object

~~~java
Object target = gateway;

if (target == null) {
    throw new AssertionError("Mock target đang null");
}

boolean isMockitoMock =
    Mockito.mockingDetails(target).isMock();
boolean isMockitoSpy =
    Mockito.mockingDetails(target).isSpy();
~~~

`mockingDetails(...)` là công cụ quan sát hữu ích: mock thường có `isMock() == true`, spy thông thường có **cả `isMock()` và `isSpy()` bằng `true`**. Object thật hoặc fake do ta tự viết thường có `isMock() == false`.

Các API `getInvocations()` và `printInvocations()` của `MockingDetails` có thể giúp điều tra **lịch sử của đúng mock**. Nhưng nếu `isMock() == false`, đừng suy luận object thật có lịch sử Mockito để kiểm tra.

### Bước 4: Kiểm tra service dùng instance nào

~~~java
PaymentGateway intendedMock = mock(PaymentGateway.class);
PaymentService service =
    new PaymentService(intendedMock);
~~~

Nếu service nhận một gateway khác, ví dụ `new LocalPaymentGateway()` hoặc bean từ Spring context, `verify(intendedMock)` vẫn là cú pháp hợp lệ nhưng có thể thất bại vì **không có invocation**. Đây thường là `WantedButNotInvoked`, không phải `NotAMockException`.

Hãy kiểm tra constructor injection, `@InjectMocks`, qualifier, bean override hoặc factory mà service đang dùng. Không nên sửa bằng matcher rộng nếu nguyên nhân là **nhầm instance**.

### Bước 5: Chỉ verify khi bước Act đã hoàn thành

Trong xử lý bất đồng bộ:

~~~java
CompletableFuture<Receipt> future =
    service.payAsync("ORD-1", 150_000L);

Receipt result = future.get(5, TimeUnit.SECONDS);
assertTrue(result.accepted());
verify(gateway).charge("ORD-1", 150_000L);
~~~

Đây là **đoạn minh họa cho service có `payAsync`**, không phải method trong class `PaymentService` đồng bộ ở ví dụ chính. Nếu `verify` chạy trước worker, mock có thể hợp lệ nhưng lịch sử tương tác chưa có lời gọi mong muốn, dẫn tới lỗi verification khác. **Không gọi `Thread.sleep(...)` để thay một điểm đồng bộ rõ ràng**.

### Bước 6: Sau khi sửa exception này, kiểm tra lại hợp đồng

Việc làm cho `verify(mock)` không còn ném exception **chưa đủ để khẳng định test đúng**. Tiếp tục kiểm tra:

- Test có chạy service thật và assert kết quả chính không?
- Stubbing có đúng đối số/nhánh không?
- Mọi test có fixture riêng, không dùng mock `static` chung không?
- Có chỉ verify tương tác nghiệp vụ quan trọng, tránh khóa vào implementation không?
- Adapter thật có cần integration test riêng không?

## 6. Ví dụ hoàn chỉnh Java 17, JUnit 5 và Mockito

Ví dụ dưới đây chứa các test **cố ý tạo exception sai cách trong phạm vi `assertThrows`** để nhận diện chúng, sau đó trình bày cách dùng đúng. Trong bài kiểm thử nghiệp vụ thông thường, **không tạo lỗi Mockito chỉ để test xanh**; các ví dụ cố ý sai là bài chẩn đoán công cụ.

### 6.1. Maven dependency minh họa

Với dự án có JUnit Platform/Surefire phù hợp:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Đây là các phiên bản minh họa được ghim, **không phải khẳng định phiên bản mới nhất**. Test dùng Java 17, không cần Spring, database, HTTP server hay mạng thật.

### 6.2. File test tự chứa

Tạo `src/test/java/demo/InvalidMockReferenceTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;
import org.mockito.exceptions.misusing.NotAMockException;
import org.mockito.exceptions.misusing.NullInsteadOfMockException;
import org.mockito.exceptions.verification.WantedButNotInvoked;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class InvalidMockReferenceTest {

    record Receipt(String orderId, boolean accepted) {}

    interface PaymentGateway {
        Receipt charge(String orderId, long amountCents);
    }

    // Object Java thật; không phụ thuộc network.
    static final class LocalPaymentGateway
            implements PaymentGateway {
        @Override
        public Receipt charge(String orderId, long amountCents) {
            return new Receipt(orderId, true);
        }
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        Receipt pay(String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Dữ liệu thanh toán không hợp lệ");
            }
            return gateway.charge(orderId, amountCents);
        }
    }

    // Fixture chưa được Mockito xử lý khi chỉ "new Holder()".
    static final class UninitializedHolder {
        @Mock
        PaymentGateway gateway;
    }

    @Mock
    PaymentGateway gateway;

    @InjectMocks
    PaymentService service;

    @Test
    void verifyingRealObjectRaisesNotAMockException() {
        PaymentGateway real = new LocalPaymentGateway();

        assertFalse(mockingDetails(real).isMock());
        assertThrows(
            NotAMockException.class,
            () -> verify(real).charge("ORD-1", 150_000L));
    }

    @Test
    void verifyingRealServiceAlsoRaisesNotAMockException() {
        // @InjectMocks inject dependency; nó không tạo mock SUT.
        assertNotNull(service);
        assertFalse(mockingDetails(service).isMock());

        assertThrows(
            NotAMockException.class,
            () -> verify(service).pay("ORD-1", 150_000L));
    }

    @Test
    void verifyingNullRaisesNullInsteadOfMockException() {
        PaymentGateway missing = null;

        assertThrows(
            NullInsteadOfMockException.class,
            () -> verify(missing).charge("ORD-1", 150_000L));
    }

    @Test
    void rawAnnotatedHolderIsNullUntilInitialized() {
        UninitializedHolder holder = new UninitializedHolder();

        assertNull(holder.gateway);
        assertThrows(
            NullInsteadOfMockException.class,
            () -> verify(holder.gateway)
                .charge("ORD-1", 150_000L));
    }

    @Test
    void openMocksInitializesAnnotationsOnTheCorrectHolder()
            throws Exception {

        UninitializedHolder holder = new UninitializedHolder();
        assertNull(holder.gateway);

        try (AutoCloseable registration =
                 MockitoAnnotations.openMocks(holder)) {

            assertNotNull(holder.gateway);
            assertTrue(mockingDetails(holder.gateway).isMock());

            holder.gateway.charge("ORD-2", 120_000L);
            verify(holder.gateway).charge("ORD-2", 120_000L);
        }
    }

    @Test
    void verifiesDependencyInsteadOfService() {
        Receipt expected = new Receipt("ORD-3", true);
        when(gateway.charge("ORD-3", 200_000L))
            .thenReturn(expected);

        // @InjectMocks đã cấp đúng gateway mock cho service.
        Receipt actual = service.pay("ORD-3", 200_000L);

        assertEquals(expected, actual);
        verify(gateway).charge("ORD-3", 200_000L);
    }

    @Test
    void verifyingReturnedRealValueIsWrongTarget() {
        Receipt expected = new Receipt("ORD-4", true);
        when(gateway.charge("ORD-4", 100_000L))
            .thenReturn(expected);

        Receipt returned = service.pay("ORD-4", 100_000L);
        assertEquals(expected, returned);

        // Kết quả trả về không phải Mockito mock.
        assertThrows(
            NotAMockException.class,
            () -> verify(returned));

        // Mục tiêu đúng là dependency đã nhận lời gọi.
        verify(gateway).charge("ORD-4", 100_000L);
    }

    @Test
    void verifyingUnstubbedNullResultIsWrongTarget() {
        // Đáp án mặc định cho kiểu Receipt tham chiếu là null.
        Receipt returned = gateway.charge("ORD-5", 75_000L);
        assertNull(returned);

        assertThrows(
            NullInsteadOfMockException.class,
            () -> verify(returned));

        verify(gateway).charge("ORD-5", 75_000L);
    }

    @Test
    void spyIsAlsoAValidVerificationTarget() {
        PaymentGateway gatewaySpy = spy(new LocalPaymentGateway());

        assertTrue(mockingDetails(gatewaySpy).isMock());
        assertTrue(mockingDetails(gatewaySpy).isSpy());

        PaymentService withSpy = new PaymentService(gatewaySpy);
        assertEquals(
            new Receipt("ORD-6", true),
            withSpy.pay("ORD-6", 300_000L));

        verify(gatewaySpy).charge("ORD-6", 300_000L);
    }

    @Test
    void wrongButValidMockGivesWantedButNotInvoked() {
        PaymentGateway used = mock(PaymentGateway.class);
        PaymentGateway other = mock(PaymentGateway.class);

        PaymentService localService = new PaymentService(used);
        when(used.charge("ORD-7", 180_000L))
            .thenReturn(new Receipt("ORD-7", true));

        assertTrue(
            localService.pay("ORD-7", 180_000L).accepted());

        // "other" vẫn là mock hợp lệ, nhưng không nhận lời gọi.
        assertThrows(
            WantedButNotInvoked.class,
            () -> verify(other).charge("ORD-7", 180_000L));

        verify(used).charge("ORD-7", 180_000L);
        verifyNoInteractions(other);
    }

    @Test
    void invalidInputStopsBeforeGatewayInvocation() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.pay(" ", 100_000L));

        verifyNoInteractions(gateway);
    }
}
~~~

Ví dụ có **mười một test** độc lập. Một số test cố tình truyền object thật hoặc `null` cho `verify(...)` trong `assertThrows` để minh họa đúng loại ngoại lệ. Các test còn lại cho thấy cách sửa: khởi tạo annotation đúng lifecycle, chạy service thật, verify dependency mock, phân biệt spy với object thật, và nhận biết trường hợp **mock hợp lệ nhưng sai instance**.

Với Maven có Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=InvalidMockReferenceTest test
~~~

Kết quả **dự kiến** là `11 tests, 0 failures, 0 errors` trong môi trường tương thích. Đây là dự kiến theo thiết kế mã ví dụ, **không phải kết quả đã chạy build thực tế** khi biên soạn bài.

## 7. Những chỗ dễ nhầm khi đọc kết quả test

### 7.1. `@InjectMocks` dùng đúng nhưng `verify(service)` vẫn sai

`@InjectMocks` giúp Mockito cấp dependency cho `service`. Khi test gọi `service.pay(...)`, code nghiệp vụ chạy thật. Không cần `verify(service)` để xác nhận rằng mình đã gọi method từ test: test **đã trực tiếp gọi method đó** trong bước Act.

Thay vì vậy:

~~~java
Receipt result = service.pay("ORD-3", 200_000L);

assertEquals(
    new Receipt("ORD-3", true), result);
verify(gateway).charge("ORD-3", 200_000L);
~~~

Đây là cách bảo vệ **kết quả trả về** và **tương tác ở ranh giới**. Nếu refactor service nhưng hợp đồng không đổi, test vẫn có ý nghĩa.

### 7.2. `@Mock` nhìn có vẻ hợp lệ nhưng vẫn null

Ở test `rawAnnotatedHolderIsNullUntilInitialized`, class `UninitializedHolder` được tạo bằng `new` nhưng không được xử lý annotations. Việc test chính có `@ExtendWith(MockitoExtension.class)` không đồng nghĩa mọi holder mới tạo cũng được xử lý.

Test `openMocksInitializesAnnotationsOnTheCorrectHolder` cho thấy phải gọi `openMocks(holder)` **trên chính holder** nếu muốn các trường `@Mock` bên trong holder được khởi tạo.

Đối với hầu hết unit test nhỏ, tốt hơn nên để field `@Mock` ngay trên lớp test dùng MockitoExtension, hoặc dùng `mock(PaymentGateway.class)` tường minh trong fixture helper.

### 7.3. Kết quả trả về không phải mock

Nếu `gateway.charge(...)` trả một `Receipt`, lời gọi:

~~~java
verify(gateway.charge("ORD-4", 100_000L));
~~~

là sai vì Mockito nhận `Receipt` thay cho `PaymentGateway`. Dù `Receipt` đúng nghiệp vụ, nó vẫn không phải mock.

Nếu `charge(...)` chưa stub và trả `null`, đó lại là tình huống `NullInsteadOfMockException`. Do vậy, **cùng một kiểu viết sai có thể dẫn tới hai exception khác nhau tùy giá trị trả về**.

### 7.4. Mock hợp lệ nhưng service không dùng

Ở test `wrongButValidMockGivesWantedButNotInvoked`, hai đối tượng `used` và `other` đều là Mockito mock, nhưng chỉ `used` được truyền cho service. `verify(other)` thất bại với một lỗi verification như `WantedButNotInvoked`.

Đừng “sửa” bằng cách tạo mock mới hoặc đổi matcher thành `anyString()`. Cần xác nhận test đang verify **chính instance service đã nhận**. Trường hợp này thường gặp với:

- Service tự tạo collaborator bằng `new`.
- Có hai mock cùng interface trong fixture.
- `@InjectMocks` được khởi tạo ở thời điểm khác mong đợi.
- Spring `@Autowired` service nhưng test chỉ tạo field Mockito `@Mock` riêng, không thay bean trong `ApplicationContext`.

Với Spring context, cần phân biệt `org.mockito.Mock` với cơ chế **bean override** của Spring Test, chẳng hạn `@MockitoBean` trong phiên bản Spring Framework hỗ trợ. Một field mock Mockito độc lập không tự thay bean mà Spring đã inject.

## 8. Hai exception này khác những lỗi Mockito nào?

| Ngoại lệ hoặc tín hiệu | Dấu hiệu chính | Khác với hai lỗi đang học |
| --- | --- | --- |
| `NotAMockException` | API yêu cầu mock nhận một object thật/fake hoặc object khác không do Mockito tạo. | Vấn đề là **loại đối tượng đích**. |
| `NullInsteadOfMockException` | API yêu cầu mock nhận `null`, ví dụ `verify(null)`. | Vấn đề là **tham chiếu không tồn tại**. |
| `WantedButNotInvoked` | Mock hợp lệ nhưng không thấy lời gọi mong đợi. | Kiểm tra **đúng instance, Act đã chạy và đối số**. |
| `TooManyActualInvocations` | Lời gọi xảy ra nhiều hơn số lần verify mong muốn. | Mock hợp lệ; vấn đề là **số lần tương tác**. |
| `ArgumentsAreDifferent` hoặc lỗi verification tương đương | Có lời gọi trên mock nhưng đối số không khớp. | Vấn đề là **đối số**, không phải loại object. |
| `MissingMethodInvocationException` | Dùng `when(...)` với biểu thức không phải lời gọi method trên mock thích hợp, ví dụ một method thật. | Lỗi **cấu hình stubbing**, không nhất thiết là `NotAMockException`. |
| `InvalidUseOfMatchersException` | Trộn matcher và literal trong cùng lời gọi hoặc dùng matcher sai ngữ cảnh. | Sửa quy tắc matcher, không thay mock thành object khác. |
| `UnnecessaryStubbingException` | Stubbing khai báo nhưng không được sử dụng trong strict stubbing. | Mock tồn tại; vấn đề là **fixture dư thừa**. |
| `NullPointerException` | Có thể phát sinh trước khi Mockito validate đối tượng, ví dụ dereference một field null ở mã Java khác. | Cần xem **điểm ném lỗi** và stack trace thực tế. |

Ví dụ:

~~~java
// Không phải NotAMockException điển hình:
when(new LocalPaymentGateway()
    .charge("ORD-1", 100L))
    .thenReturn(new Receipt("ORD-1", true));
~~~

`when(...)` cần một **method invocation của Mockito mock** để thiết lập stubbing; với lời gọi Java thật, lỗi thường được báo dưới dạng `MissingMethodInvocationException`. Không nên quy mọi lỗi “đối tượng không đúng” về `NotAMockException` mà không đọc chính xác API gây lỗi.

## 9. Quy trình sửa lỗi gọn cho một pull request

| Bước | Câu hỏi | Hành động cụ thể |
| --- | --- | --- |
| 1. Khoanh vùng | Lỗi ném ở `verify`, `reset`, `when` hay setup? | Đọc stack trace và dòng test đầu tiên dẫn đến Mockito. |
| 2. Kiểm tra null | Target có đang `null` không? | `assertNotNull(target)` gần fixture; xem `@Mock` lifecycle. |
| 3. Phân loại mock | Target có do Mockito tạo không? | `mockingDetails(target).isMock()` sau khi đã loại null. |
| 4. Xem dấu ngoặc | Có viết `verify(mock.method())` không? | Đổi thành `verify(mock).method()`. |
| 5. Xem vai trò | Đang verify service thật, fake hay collaborator? | Assert service/fake state; chỉ verify mock/spy có lý do. |
| 6. Xem instance | SUT có nhận chính mock target không? | Kiểm tra constructor injection, `@InjectMocks`, bean override. |
| 7. Xem timing | Worker đã hoàn thành chưa? | Chờ future/latch thích hợp trước verification. |
| 8. Xem hợp đồng | Assert kết quả và exception đã đủ chưa? | Bỏ verification nội bộ không cần thiết; giữ test ít vỡ khi refactor. |

### Một đoạn chẩn đoán an toàn

~~~java
static void describeMockReference(String label, Object value) {
    if (value == null) {
        System.out.println(label + ": null");
        return;
    }

    boolean mock = mockingDetails(value).isMock();
    boolean spy = mockingDetails(value).isSpy();

    System.out.println(label + ": type="
        + value.getClass().getName()
        + ", mock=" + mock
        + ", spy=" + spy);
}
~~~

Đây là **helper chẩn đoán** cần import tĩnh `org.mockito.Mockito.mockingDetails`, không phải file test độc lập. Chỉ dùng trong môi trường test và **không in nội dung bí mật của dependency** ra log chung.

Nếu `mock == true` nhưng `verify(...)` vẫn không thấy lời gọi, việc tiếp theo là kiểm tra identity của instance và lịch sử invocation, không phải tiếp tục tìm một `NotAMockException` không còn tồn tại.

## 10. Khi test phụ thuộc vào static hoặc constructor mocking

Hai cơ chế này **khác với cách verify một mock instance thông thường**.

### Static method

Đối với scoped static mocking, sử dụng API của `MockedStatic<T>`:

~~~java
try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {

    clock.when(LegacyClock::todayUtc)
        .thenReturn("2031-03-04");

    assertEquals(
        "2031-03-04",
        LegacyClock.todayUtc());

    clock.verify(LegacyClock::todayUtc);
}
~~~

Đoạn này minh họa cách dùng với một class `LegacyClock` có method static `todayUtc()`, cần khai báo class/import `MockedStatic` trong dự án; không thuộc ví dụ chạy độc lập ở phần 6.

Không gọi `verify(LegacyClock.class)` rồi kỳ vọng Mockito kiểm tra các static invocations như mock instance. `Class<LegacyClock>` là đối tượng `Class` bình thường, không phải mock do Mockito tạo. Hơn nữa, scoped static mocking thường có **phạm vi theo thread**, nên test thread mở scope không tự bảo đảm worker thread sẽ nhìn thấy stub static.

### Constructor interception

Với `MockedConstruction<Client>`:

~~~java
try (MockedConstruction<LegacyClient> constructed =
         mockConstruction(LegacyClient.class)) {

    // Gọi code thật thực hiện new LegacyClient().
    legacyService.run();

    assertEquals(1, constructed.constructed().size());
    LegacyClient clientMock =
        constructed.constructed().get(0);
    verify(clientMock).send();
}
~~~

Đây là **phác thảo cấu trúc**, cần `LegacyClient`, `legacyService` và các import tương ứng. `constructed()` cung cấp mock instance do scope tạo, khi đó `verify(clientMock)` có mục tiêu hợp lệ. Ngược lại, nếu tự `new LegacyClient()` **ngoài scope**, đó thường là object thật và `verify(realClient)` không hợp lệ.

**Khuyến nghị:** ưu tiên constructor injection, `Clock`, interface hoặc factory có seam rõ ràng khi có thể. Chỉ dùng static/constructor mocking có phạm vi hẹp cho mã cũ chưa thể cải tiến ngay.

## 11. Trường hợp JUnit 5, Spring và kiểm thử song song

### JUnit Jupiter và MockitoExtension

Với JUnit 5, cách phổ biến để khởi tạo field `@Mock` là `@ExtendWith(MockitoExtension.class)`. Nếu dùng `MockitoAnnotations.openMocks(this)` thay extension, phải quản lý `AutoCloseable` và bảo đảm không mở nhiều phiên trùng trên cùng fixture.

Nếu có `@Nested`, vòng đời các lớp test lồng nhau và field được khởi tạo phải được cân nhắc theo cấu trúc JUnit thực tế. Không giữ một mock `static` chung chỉ để nhiều nested test dùng tiện; điều này có thể làm test phụ thuộc thứ tự chạy.

### Spring bean không tự bị thay bởi `@Mock`

Trong Spring context test:

~~~java
@Mock
PaymentGateway gateway;

@Autowired
PaymentService service;
~~~

`gateway` có thể là mock hợp lệ, nhưng `service` do Spring tạo có thể vẫn sử dụng bean gateway khác. Khi đó `verify(gateway)` **không ném `NotAMockException`**, mà thường thất bại vì không có tương tác.

Nếu mục tiêu là thay dependency mà Spring inject, cần cơ chế bean override của Spring Test thích hợp với phiên bản dự án, ví dụ `@MockitoBean` khi Spring Framework hỗ trợ. Nếu chỉ kiểm tra logic service, bỏ Spring context và tự tạo `new PaymentService(gateway)` thường đơn giản hơn.

### Đa luồng và verification quá sớm

Nếu worker gọi một mock đã được cấu hình đúng nhưng test `verify` trước khi worker hoàn thành, thông báo có thể là `WantedButNotInvoked`. Đừng hiểu thành `NotAMockException`. Hãy chờ `Future.get(timeout, unit)`, `CompletableFuture` kết quả hoặc tín hiệu đồng bộ đáng tin, rồi verify. Không thay đồng bộ bằng `Thread.sleep(...)`.

Ngoài ra, tránh reset/restub cùng mock trong lúc worker đang sử dụng. Mockito không phải cơ chế thay thế lock hay transaction cho logic nghiệp vụ.

## 12. Những sai lầm chẩn đoán thường gặp

| Sai lầm | Vì sao không hiệu quả | Cách sửa |
| --- | --- | --- |
| Thấy `NotAMockException` rồi chuyển mọi matcher sang `any()` | Matcher không đổi bản chất object thật thành Mockito mock. | Kiểm tra target `verify` và cách nó được tạo. |
| Thấy `NullInsteadOfMockException` rồi gọi `lenient()` | Lenient chỉ liên quan strictness/stubbing, không khởi tạo field null. | Dùng MockitoExtension hoặc openMocks đúng cách. |
| Dùng `verify(service)` với SUT tạo bởi `@InjectMocks` | SUT là object thật. | Assert output, verify collaborator `@Mock`. |
| Dùng `verify(fake)` với fake in-memory | Fake không phải Mockito mock. | Assert state/đầu ra của fake. |
| Dùng `verify(mock.method())` | Mockito nhận kết quả trả về, có thể là object thật hoặc null. | `verify(mock).method()`. |
| Thêm `@Mock` vào helper rồi không khởi tạo annotations | Field vẫn null. | Tạo mock tường minh hoặc gọi openMocks trên đúng holder. |
| Tạo lại mock sau khi inject vào service | Service giữ mock cũ, test verify mock mới. | Inject một instance ổn định trong fixture. |
| Dùng MockitoExtension cùng openMocks không chủ đích | Có thể khiến field bị khởi tạo lại, nhầm instance. | Chọn một cách quản lý lifecycle. |
| Chỉ đọc tên exception mà không xem dòng gây lỗi | Có thể chẩn đoán nhầm `when(real)` hoặc lỗi matcher. | Đọc stack trace, xác định API Mockito đang được gọi. |
| Verify ngay sau khi submit worker | Invocation có thể chưa xảy ra. | Chờ completion của đường xử lý cần kiểm tra. |
| Thêm `reset` để “chữa” nhầm instance | Reset không khiến SUT dùng đúng mock. | Sửa wiring/injection, tránh shared state. |
| Test chỉ mong ném Mockito exception | Có thể xanh dù nghiệp vụ chưa được kiểm tra. | Dùng test tái hiện lỗi cho học tập; test sản phẩm phải assert hành vi. |

## 13. Bài luyện tập

Thực hiện các thử nghiệm sau trong `InvalidMockReferenceTest`, mỗi thử nghiệm nên là một test độc lập:

1. **Object thật:** tạo `new LocalPaymentGateway()`, gọi `verify(real)` trong `assertThrows(NotAMockException.class, ...)` và dùng `mockingDetails(real).isMock()` để giải thích kết quả.
2. **SUT thật:** kiểm tra `@InjectMocks PaymentService service` và dự đoán kết quả khi `verify(service)`. Viết lại test bằng assertion kết quả trả về và `verify(gateway)`.
3. **Field null:** tạo `UninitializedHolder`, kiểm tra field `gateway` ban đầu là null, rồi dùng `openMocks(holder)` để khởi tạo và đóng đúng vòng đời.
4. **Sai dấu ngoặc:** giải thích thứ tự đánh giá của `verify(gateway.charge(...))`. Viết cú pháp đúng `verify(gateway).charge(...)` và so sánh invocation được ghi.
5. **Hai loại kết quả:** cho `charge` trả `Receipt` thật ở một test, trả `null` ở test khác; giải thích vì sao truyền kết quả ấy vào `verify` dẫn đến hai loại lỗi khác nhau.
6. **Spy:** tạo `spy(new LocalPaymentGateway())`, kiểm tra `isMock/isSpy` và gọi `verify(spy).charge(...)` sau khi service chạy. Liệt kê rủi ro nếu gateway thật có I/O.
7. **Hai mock:** tạo `used` và `other`, chỉ inject `used` vào service; quan sát `verify(other)` dẫn đến lỗi **khác** hai lỗi chính đang học.
8. **Strictness:** tạo một stub không được dùng trong test có MockitoExtension và quan sát loại lỗi. Vì sao `lenient()` không giúp giải quyết `verify(null)`?
9. **Spring wiring:** tưởng tượng service do `@Autowired` tạo, còn gateway là Mockito `@Mock` trên test. Xác định test cần unit test thuần hay bean override và tại sao `verify(gateway)` có thể không thấy invocation.
10. **Đa luồng:** cho service chạy qua executor và trả future, chờ future hoàn tất trước khi verify. Phân biệt test verify quá sớm với test target null.
11. **Code review:** rà một đoạn test dùng cả `@Mock`, `@InjectMocks` và `MockitoAnnotations.openMocks(this)` bên cạnh MockitoExtension. Đề xuất fixture đơn giản, một cơ chế khởi tạo và không chia sẻ mock.
12. **Chẩn đoán thông báo:** dựa trên bảng phần 8, gán từng tình huống vào `NotAMockException`, `NullInsteadOfMockException`, `MissingMethodInvocationException` hoặc `WantedButNotInvoked` mà không chạy code.

### Checklist trước khi kết luận đã sửa xong

- Dòng ném lỗi có phải `verify(reference)` không, hay là `when(...)`/API khác?
- `reference` có `null` không? Nếu có, vì sao fixture chưa khởi tạo?
- Nếu không null, `mockingDetails(reference).isMock()` có `true` không?
- Target có phải SUT thật, fake, spy hay dependency mock?
- Có viết `verify(mock.method())` thay cho `verify(mock).method()` không?
- `@Mock` có đúng import và được quản lý bởi MockitoExtension/openMocks không?
- Service có dùng **chính instance** mà test đang verify không?
- Nếu có Spring hoặc executor, wiring và thời điểm verification đã đúng chưa?
- Assertion về giá trị, exception và side effect nghiệp vụ có còn đầy đủ không?
- Test có tránh verify mọi chi tiết nội bộ chỉ để tăng số lượng interaction không?

**Tiêu chí hoàn thành:** người học phân biệt được `NotAMockException` do truyền object không phải Mockito mock với `NullInsteadOfMockException` do truyền `null`; biết phát hiện field `@Mock` chưa khởi tạo, nhầm service `@InjectMocks` là mock, dùng sai dấu ngoặc `verify(...)` và verify nhầm instance. Sau khi sửa, test phải bảo vệ hành vi service bằng assertion và verification vừa đủ.

**Ghi nhớ:** trước khi sửa stubbing hoặc matcher, hãy xác định **đối tượng được truyền vào Mockito**. `verify(real)` là sai vì object **không phải mock**; `verify(null)` là sai vì **không có object**; `verify(wrongMock)` là một lỗi **tương tác khác**. Để test bền vững, giữ service thật, mock đúng dependency, khởi tạo fixture nhất quán, chờ đường xử lý hoàn thành và chỉ verify những tương tác thuộc hợp đồng.
