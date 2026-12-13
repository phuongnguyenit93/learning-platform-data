# Khởi tạo và đóng tài nguyên bằng `MockitoAnnotations.openMocks`

Trong unit test Java, annotation như `@Mock`, `@Spy`, `@Captor` và `@InjectMocks` giúp khai báo các đối tượng phục vụ kiểm thử một cách ngắn gọn. Tuy nhiên, **chỉ đặt annotation lên trường không tự làm cho trường đó được khởi tạo**. Nếu không sử dụng bộ tích hợp Mockito phù hợp với test runner, ta phải chủ động yêu cầu Mockito xử lý các annotation này.

`MockitoAnnotations.openMocks(testInstance)` là một cách làm điều đó. Phương thức quét các trường được gắn annotation trong đối tượng test, khởi tạo chúng và trả về một `AutoCloseable` để **đóng tài nguyên sau khi test đã sử dụng xong**. Hiểu đúng vòng đời này đặc biệt quan trọng khi dự án có nhiều test, chạy song song, hoặc sử dụng mock maker và các tính năng mocking cần tài nguyên riêng.

Bài học thuộc chương **Khởi tạo mock** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Mục tiêu là sử dụng được `openMocks` trong JUnit 5, biết khi nào thay bằng `MockitoExtension`, tránh rò rỉ tài nguyên và giữ unit test tập trung vào hành vi cần kiểm thử, thay vì kiểm tra mọi tương tác nội bộ.

## 1. `openMocks` làm gì?

Chữ ký sử dụng thông thường:

```java
AutoCloseable mocks = MockitoAnnotations.openMocks(this);
```

Trong một lớp test, `this` là đối tượng test chứa các trường được đánh dấu bằng annotation của Mockito.

| Annotation | Vai trò khi được khởi tạo |
| --- | --- |
| `@Mock` | Tạo mock cho một kiểu phụ thuộc để stub kết quả và/hoặc xác minh tương tác |
| `@Spy` | Tạo spy bao quanh một đối tượng có hành vi thực; dùng cẩn thận vì lời gọi thực có thể xảy ra |
| `@Captor` | Tạo `ArgumentCaptor<T>` để thu thập đối số trong bước `verify` |
| `@InjectMocks` | Thử tạo đối tượng cần kiểm thử và tiêm các mock/spy hiện có qua constructor, setter hoặc field theo khả năng của Mockito |

`openMocks` chủ yếu **khởi tạo các trường được annotate** và cung cấp một handle để dọn dẹp. Nó không tự chạy test, không tự xác minh `verify(...)`, cũng không có nhiệm vụ tự định nghĩa kết quả cho mock. Chức năng của `@InjectMocks` là tiện ích lắp ráp đơn giản, không phải DI container đầy đủ: nếu thiếu phụ thuộc hoặc không tiêm được, hãy xem lại cách khởi tạo thay vì mặc định tin rằng mọi trường đã được nối đúng.

### Tại sao phương thức trả về `AutoCloseable`?

Mockito có thể sử dụng plugin/mock maker với vòng đời cần được kết thúc đúng cách. Tài liệu API khuyến nghị giữ handle do `openMocks` trả về rồi gọi `close()` sau khi test hoàn tất, đặc biệt khi dùng các cơ chế mock maker có tài nguyên riêng hoặc một số kiểu mocking. Vì thế cần coi giá trị trả về như **tài nguyên có phạm vi sống rõ ràng**, thay vì bỏ qua.

Lưu ý: không phải mỗi `@Mock` đơn giản đều tạo ra một tài nguyên hệ điều hành riêng. Việc đóng handle là cách quản lý vòng đời của **phiên khởi tạo annotation** nhất quán, không phải bằng chứng mỗi mock có socket, thread hoặc file phải giải phóng.

## 2. Vòng đời chuẩn trong JUnit 5

Thông thường, ta mở tài nguyên trong `@BeforeEach` và đóng trong `@AfterEach`:

```mermaid
flowchart TD
    A[JUnit tạo instance test] --> B["@BeforeEach: openMocks(this)"]
    B --> C["Mockito khởi tạo @Mock, @Captor, @InjectMocks"]
    C --> D["@Test: stubbing, gọi mã nghiệp vụ, assertion"]
    D --> E["@AfterEach: close()"]
    E --> F[Hoàn tất lượt test]
```

Mẫu cơ bản:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

class ExchangeRateServiceTest {
    @Mock
    RateProvider rateProvider;

    private AutoCloseable mocks;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        if (mocks != null) {
            mocks.close();
        }
    }

    @Test
    void convertsAmountUsingRateFromProvider() {
        when(rateProvider.usdToVnd()).thenReturn(25_000L);
        ExchangeRateService service = new ExchangeRateService(rateProvider);

        assertEquals(50_000L, service.convertUsdToVnd(2));
    }
}

interface RateProvider {
    long usdToVnd();
}

final class ExchangeRateService {
    private final RateProvider rateProvider;

    ExchangeRateService(RateProvider rateProvider) {
        this.rateProvider = rateProvider;
    }

    long convertUsdToVnd(long usd) {
        return usd * rateProvider.usdToVnd();
    }
}
```

**Điều quan trọng trong ví dụ:**

1. `@Mock` đánh dấu trường `rateProvider`; `openMocks(this)` mới là lời gọi khởi tạo mock thực tế.
2. `@BeforeEach` chạy trước mỗi test, nên các test có phiên khởi tạo annotation riêng, tránh vô tình dùng lại lời gọi hoặc stubbing giữa các test.
3. Giá trị `mocks` được giữ đến `@AfterEach`. Đừng gọi `close()` ngay sau `openMocks` rồi mới bắt đầu stub hoặc chạy mã nghiệp vụ.
4. `@AfterEach` là nơi thích hợp để dọn dẹp kể cả khi assertion của test thất bại. `throws Exception` là cách hợp lệ để xử lý chữ ký `AutoCloseable.close()`; không nên bắt rồi nuốt lỗi đóng tài nguyên.
5. Assertion kiểm tra kết quả trả về; không cần bổ sung `verify(rateProvider)` nếu số lần tương tác với provider không phải một yêu cầu riêng của hành vi này.

Khi khai báo `mocks` như một trường của test, hãy giữ nó ở phạm vi instance, không dùng `static` để chia sẻ handle giữa các test. Với vòng đời mặc định của JUnit Jupiter (mỗi phương thức có một instance test), mẫu trên có ranh giới rõ ràng. Nếu sử dụng `@TestInstance(PER_CLASS)` hoặc test chạy song song, càng cần chú ý việc không tái sử dụng một handle/mocks đang hoạt động ở lượt test khác.

## 3. Ví dụ đầy đủ: `@Mock`, `@InjectMocks` và `@Captor`

Giả sử một service xử lý thanh toán: nó gọi cổng thanh toán để nhận mã biên nhận, rồi ghi sự kiện audit. Test cần kiểm tra mã biên nhận trả về và nội dung sự kiện gửi ra ngoài.

Mã nghiệp vụ (ví dụ dùng `record` của Java 16 trở lên, có thể dùng Java 17):

```java
interface PaymentGateway {
    String charge(String orderId, long amountInCents);
}

interface AuditSink {
    void record(PaymentEvent event);
}

record PaymentEvent(String orderId, String receiptId) {}

final class PaymentService {
    private final PaymentGateway paymentGateway;
    private final AuditSink auditSink;

    PaymentService(PaymentGateway paymentGateway, AuditSink auditSink) {
        this.paymentGateway = paymentGateway;
        this.auditSink = auditSink;
    }

    String pay(String orderId, long amountInCents) {
        if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Thông tin thanh toán không hợp lệ");
        }

        String receiptId = paymentGateway.charge(orderId, amountInCents);
        auditSink.record(new PaymentEvent(orderId, receiptId));
        return receiptId;
    }
}
```

Unit test với JUnit 5 và Mockito:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaymentServiceTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    AuditSink auditSink;

    @InjectMocks
    PaymentService paymentService;

    @Captor
    ArgumentCaptor<PaymentEvent> eventCaptor;

    private AutoCloseable mocks;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        if (mocks != null) {
            mocks.close();
        }
    }

    @Test
    void returnsReceiptAndRecordsPaymentEvent() {
        when(paymentGateway.charge("ORDER-42", 20_000L))
            .thenReturn("RECEIPT-9");

        String receipt = paymentService.pay("ORDER-42", 20_000L);

        assertEquals("RECEIPT-9", receipt);
        verify(auditSink).record(eventCaptor.capture());

        PaymentEvent sentEvent = eventCaptor.getValue();
        assertEquals("ORDER-42", sentEvent.orderId());
        assertEquals("RECEIPT-9", sentEvent.receiptId());
    }
}
```

Ở đây:

- `@Mock` tạo các cộng tác viên độc lập, không gọi cổng thanh toán hoặc audit thật.
- `@InjectMocks` yêu cầu Mockito thử tạo `PaymentService` và truyền hai mock vào constructor của nó.
- `when(...).thenReturn(...)` cho service một câu trả lời có chủ đích từ gateway; mock này đang được dùng như **stub** ở lời gọi đó.
- `verify(auditSink).record(eventCaptor.capture())` xác minh một tương tác nghiệp vụ có ý nghĩa rồi lấy dữ liệu đã gửi bằng `ArgumentCaptor`.
- `mocks.close()` kết thúc vòng đời khởi tạo annotation **sau** khi test đã thực hiện các assertion và verify.

Đây là ví dụ xác minh có chọn lọc: không nhất thiết verify mọi phương thức nội bộ. Câu trả lời và sự kiện audit là hành vi người dùng hoặc hệ thống ngoài có thể quan sát. Nếu chỉ kiểm tra việc từ chối đầu vào không hợp lệ, một mock được truyền vào nhưng không được sử dụng có thể chỉ đóng vai **dummy**.

**Cẩn thận với `@InjectMocks`:** Mockito thử constructor injection trước và có thể dùng thêm setter/field injection tùy trường hợp, nhưng không có nghĩa nó luôn tạo được một đối tượng hợp lệ. Khi cấu trúc phụ thuộc phức tạp hoặc cần thể hiện rõ wiring, cách sau dễ đọc hơn:

```java
@BeforeEach
void setUp() {
    mocks = MockitoAnnotations.openMocks(this);
    paymentService = new PaymentService(paymentGateway, auditSink);
}
```

Để dùng đoạn thay thế này, khai báo `PaymentService paymentService;` **không có `@InjectMocks`**. Chỉ dùng một cách khởi tạo service để tránh lắp ráp lặp. Constructor injection tường minh thường giúp phát hiện dependency còn thiếu ngay khi viết test.

## 4. Thêm `openMocks` khi nào, và khi nào không?

| Cách tạo mock | Cần tự gọi `openMocks`? | Ai quản lý vòng đời? |
| --- | --- | --- |
| Trường có `@Mock`/`@Captor`, không có Mockito extension hoặc runner | **Có** | Test mở bằng `openMocks(this)` rồi đóng handle |
| Chỉ gọi `Mockito.mock(SomeType.class)` trực tiếp trong test | **Không** | Không có phiên khởi tạo annotation bằng `openMocks` |
| Dùng `@ExtendWith(MockitoExtension.class)` trong JUnit 5 | **Không** | Mockito extension khởi tạo và quản lý vòng đời annotation |
| JUnit 4 dùng `MockitoJUnitRunner` hoặc `MockitoRule` | Thông thường **không** | Runner/rule đảm trách phần tích hợp với JUnit 4 |
| Dùng `Mockito.mockStatic(...)`/`mockConstruction(...)` thủ công | **Không phải qua `openMocks`** | Đóng trực tiếp các scope này bằng `close()` hoặc try-with-resources |

Điểm phân biệt: **`Mockito.mock(...)` tạo mock trực tiếp, còn `MockitoAnnotations.openMocks(...)` xử lý các trường annotation trên một đối tượng test**. Nếu một lớp test không có những annotation cần khởi tạo, thêm `openMocks` thường không mang lợi ích.

### `MockitoExtension` thường gọn hơn trong JUnit 5

Nếu dự án đã có `org.mockito:mockito-junit-jupiter`, cách tích hợp thông dụng là:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ExchangeRateServiceWithExtensionTest {
    @Mock
    RateProvider rateProvider;

    @Test
    void convertsAmountUsingRateFromProvider() {
        when(rateProvider.usdToVnd()).thenReturn(25_000L);
        ExchangeRateService service = new ExchangeRateService(rateProvider);

        assertEquals(50_000L, service.convertUsdToVnd(2));
    }
}
```

Extension hỗ trợ khởi tạo annotated fields, quản lý vòng đời và tích hợp các kiểm tra về stubbing/strictness của Mockito với JUnit Jupiter. Với cách này, **không viết thêm `@BeforeEach openMocks(this)` hoặc `@AfterEach close()` cho cùng các trường**: làm vậy có thể tạo lại mock không đúng thời điểm và làm rối vòng đời.

`openMocks` vẫn hữu ích khi test không chạy qua Mockito extension/runner, khi tự viết fixture hoặc khi môi trường tích hợp yêu cầu quản lý annotation thủ công. Việc chọn extension hay thủ công nên nhất quán trong một lớp test.

## 5. Dùng try-with-resources để giới hạn phạm vi

Với một test tự quản lý annotation và không cần chia sẻ phiên khởi tạo qua các hook, ta có thể giữ tài nguyên trong một khối `try`:

```java
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

class ShortLivedMocksTest {
    @Mock
    RateProvider provider;

    @Test
    void convertsAmount() throws Exception {
        try (AutoCloseable ignored = MockitoAnnotations.openMocks(this)) {
            when(provider.usdToVnd()).thenReturn(25_000L);
            ExchangeRateService service = new ExchangeRateService(provider);

            assertEquals(75_000L, service.convertUsdToVnd(3));
        }
    }
}
```

`try-with-resources` tự gọi `close()` khi rời khối, kể cả khi assertion ném lỗi. Tất cả stubbing, lời gọi hệ thống đang test và các bước verify liên quan cần nằm **bên trong** khối. Với nhiều test cùng một lớp và cùng cần setup, `@BeforeEach`/`@AfterEach` thường đỡ lặp hơn.

**Không đóng ngay lập tức:**

```java
// Không nên viết thế này:
MockitoAnnotations.openMocks(this).close();
// ... sau đó mới dùng @Mock / @Spy để chạy test.
```

Cách trên kết thúc phiên khởi tạo trước khi mã kiểm thử sử dụng hết các tài nguyên có thể liên quan. Giá trị `AutoCloseable` phải sống đến cuối phạm vi sử dụng mock.

## 6. Những trường hợp cần quản lý tài nguyên riêng

### 6.1. `mockStatic` và `mockConstruction`

Nếu test chủ động mở một static mock hoặc constructor mock, mỗi scope trả về đối tượng cần đóng **riêng**; handle của `openMocks` không thay thế việc đóng các scope đó.

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

final class RequestIds {
    static String next() {
        return "generated";
    }
}

class RequestIdsTest {
    @Test
    void usesScopedStaticMock() {
        try (MockedStatic<RequestIds> ids = mockStatic(RequestIds.class)) {
            ids.when(RequestIds::next).thenReturn("FIXED-42");
            assertEquals("FIXED-42", RequestIds.next());
        }
        assertEquals("generated", RequestIds.next());
    }
}
```

Scope static mock thường gắn với thread đã tạo nó; để tránh tương tác giữa các test, không để scope này tồn tại lâu hơn test và không chia sẻ nó như một biến toàn cục. `MockedConstruction<T>` cũng là scope cần đóng tương tự (có thể dùng try-with-resources). Với phiên bản Mockito, mock maker hoặc JVM không hỗ trợ loại mocking này, phải xử lý tính tương thích môi trường trước; `openMocks` không tự bật mọi khả năng mocking.

### 6.2. Spy có thể thực thi hành vi thật

`@Spy` cũng được `openMocks` xử lý, nhưng spy không có ý nghĩa giống mock thuần. Khi stub spy, dạng `when(spy.realMethod()).thenReturn(...)` **có thể gọi phương thức thực ngay lúc cấu hình**. Để tránh điều đó khi phù hợp:

```java
doReturn("test-value").when(spy).readValue();
```

Đây là đoạn minh họa cú pháp: `spy` là một spy đã được tạo, `readValue()` là phương thức của đối tượng được theo dõi, cần import `org.mockito.Mockito.doReturn` theo cách dùng dự án. Không dùng spy chỉ để kiểm tra kết quả mà một fake hoặc mock đơn giản đã đáp ứng được.

## 7. Các lỗi vòng đời thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Trường `@Mock` vẫn bằng `null` khi vào test | Không gọi `openMocks`, không dùng extension/runner hoặc setup không chạy | Đảm bảo hook được JUnit nhận diện và `openMocks(this)` chạy trước test |
| `NullPointerException` ở một dependency trong `@InjectMocks` service | Tiêm không thành công hoặc bỏ sót dependency | Ưu tiên xây service bằng constructor tường minh để phát hiện thiếu phụ thuộc |
| Mock được tạo nhưng lỗi plugin khi chạy nhiều test | Có thể có vấn đề mock maker, tài nguyên hoặc classpath | Kiểm tra root cause, phiên bản Mockito/Byte Buddy/JDK và thực hiện `close()` đúng thời điểm |
| Test phụ thuộc thứ tự chạy hoặc ảnh hưởng test kế tiếp | Dùng chung trạng thái, static mock còn mở, fixture hoặc scope bị chia sẻ | Mở và đóng per-test; không chia sẻ mutable mock giữa test |
| Mockito tạo mock hai lần, stub bỗng không còn tác dụng | Kết hợp `MockitoExtension` với `openMocks` hoặc mở lại sau khi stub | Chọn đúng một cơ chế khởi tạo annotation |
| Lỗi bị che bởi `catch` rỗng trong `tearDown` | Bỏ qua exception từ `close()` | Để JUnit báo lỗi teardown; dùng `throws Exception` hoặc quản lý ngoại lệ có chủ đích |
| Mã cũ dùng `MockitoAnnotations.initMocks(this)` | API cũ đã deprecated; tương đương với việc đóng handle ngay sau mở | Chuyển sang `openMocks` và giữ handle đến `@AfterEach`, hoặc dùng `MockitoExtension` |

Nếu test dùng `@BeforeEach` mà trường vẫn `null`, kiểm tra import `org.junit.jupiter.api.BeforeEach` và cấu hình JUnit Jupiter. Trộn nhầm `@Before` của JUnit 4 với `@Test` của JUnit 5 có thể khiến setup không chạy theo cách mong đợi.

**Đừng quy mọi lỗi về thiếu `close()`.** Lỗi `Could not initialize plugin: org.mockito.plugins.MockMaker`, `NoSuchMethodError` hoặc lỗi agent attach còn có thể đến từ dependency hay JVM không tương thích. Kiểm tra stack trace và runtime classpath trước khi thay mã test.

## 8. Một số nguyên tắc giúp test dễ bảo trì

1. **Quản lý vòng đời trong đúng phạm vi:** với khởi tạo thủ công, một phiên `openMocks` cho một lượt test; đóng ở `@AfterEach` hoặc khi rời try-with-resources.
2. **Chọn một nơi khởi tạo:** dùng thủ công `openMocks` **hoặc** `MockitoExtension` cho cùng lớp test, tránh cùng lúc chạy cả hai.
3. **Để dependency rõ ràng:** `@InjectMocks` tiện, nhưng nếu luồng tiêm không rõ, dùng constructor tường minh là lựa chọn dễ xem xét hơn.
4. **Stubbing vừa đủ:** chỉ `when(...).thenReturn(...)` những câu trả lời mà kịch bản thật sự sử dụng; đừng thêm stubbing chỉ để phủ mọi method.
5. **Verify có mục đích:** tập trung kết quả trả về và tương tác với boundary quan trọng; dùng `ArgumentCaptor` khi cần kiểm tra dữ liệu được gửi, không verify mọi bước triển khai.
6. **Giữ mock đơn giản:** dùng mock/stub, dummy, fake hoặc spy theo vai trò trong từng test; không mock dữ liệu thuần khi một đối tượng giá trị thông thường đã đủ.
7. **Chẩn đoán đúng lớp lỗi:** `NullPointerException` do trường annotation chưa khởi tạo khác với lỗi plugin Byte Buddy, cũng khác với assertion sai nghiệp vụ.

### Tự kiểm tra

**Câu 1.** Trong JUnit 5 không dùng `MockitoExtension`, lớp test có `@Mock PaymentGateway gateway;` nhưng test nhận `gateway == null`. Cần kiểm tra gì trước?

**Trả lời:** bảo đảm `MockitoAnnotations.openMocks(this)` chạy trước test (ví dụ trong `@BeforeEach`); giữ handle và đóng trong `@AfterEach`.

**Câu 2.** Có nên viết `MockitoAnnotations.openMocks(this).close()` trong `@BeforeEach` để tránh quên đóng không?

**Trả lời:** không; thao tác này đóng handle quá sớm. Lưu `AutoCloseable` thành trường để đóng sau test hoặc dùng try-with-resources bao trọn phần thao tác.

**Câu 3.** Đã dùng `@ExtendWith(MockitoExtension.class)`, có cần gọi thêm `openMocks`?

**Trả lời:** không. Extension đã quản lý annotation và vòng đời; dùng lại có thể tạo mock trùng lặp.

**Câu 4.** Có thể chỉ đóng handle từ `openMocks` rồi bỏ qua `MockedStatic` đang mở thủ công không?

**Trả lời:** không. `MockedStatic` là scope độc lập và cần đóng trực tiếp, tốt nhất bằng try-with-resources.

**Ghi nhớ:** `MockitoAnnotations.openMocks(this)` **khởi tạo các trường annotation** và trả lại `AutoCloseable` để **kết thúc phiên khởi tạo sau khi test hoàn tất**. Trong JUnit Jupiter, `@BeforeEach` + `@AfterEach` là mẫu thủ công rõ ràng; `MockitoExtension` là lựa chọn tích hợp thuận tiện hơn nếu đã được cấu hình. Quản lý vòng đời đúng giúp unit test với Mockito cô lập phụ thuộc và ổn định khi refactor.
