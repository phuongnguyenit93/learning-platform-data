# Đóng tài nguyên để tránh rò rỉ cấu hình sang test khác

## Mục tiêu học tập

Khi unit test Java cần mô phỏng một phương thức `static` hoặc lời gọi `new`, Mockito cho phép mở **phạm vi mocking tạm thời** bằng `MockedStatic<T>` và `MockedConstruction<T>`. Nếu quên đóng các phạm vi này, lời gọi ở test khác có thể tiếp tục bị chặn và dùng cấu hình giả. Hậu quả thường khó nhận diện: test PASS khi chạy riêng nhưng FAIL khi chạy cả lớp, hoặc một test sau đó không thể mở mock static cho cùng kiểu.

Trong chương **Static và khởi tạo** của module thực hành test double/Mockito, bạn sẽ:

- Hiểu vì sao `MockedStatic` và `MockedConstruction` là **tài nguyên có vòng đời**, khác với một instance mock thông thường.
- Dùng `try-with-resources` để đóng scope kể cả khi assertion hoặc mã đang kiểm thử ném ngoại lệ.
- Kiểm tra hành vi bên trong và sau phạm vi để chứng minh test **không làm bẩn môi trường của test khác**.
- Biết khi nào dùng `@BeforeEach`/`@AfterEach`, `finally`, `close()` và vì sao `reset()` không phải thay thế cho `close()`.
- Nhận diện giới hạn theo **thread**, những rủi ro khi chạy song song và trường hợp constructor được gọi từ luồng bất đồng bộ.
- Quyết định khi nào nên chuyển static/constructor dependency thành interface, factory hoặc adapter được inject để giảm nguy cơ test dễ vỡ.

## 1. “Rò rỉ cấu hình” là gì?

Với mock instance, ta thường tạo một object riêng cho mỗi test:

```java
PaymentGateway gateway = org.mockito.Mockito.mock(PaymentGateway.class);
```

SUT chỉ sử dụng gateway khi nhận tham chiếu đó. Ngược lại, khi gọi:

```java
MockedStatic<FeeSchedule> fees =
    org.mockito.Mockito.mockStatic(FeeSchedule.class);
```

Mockito đăng ký **bộ điều khiển lời gọi static** của `FeeSchedule` trong phạm vi thread hiện tại. Nếu chưa đóng `fees`, những lời gọi `FeeSchedule.rateBps()` tiếp theo trên thread đó vẫn có thể chịu ảnh hưởng của static mock. Tương tự, `mockConstruction(Client.class)` chặn việc tạo instance bằng `new Client(...)` trong phạm vi đang hoạt động.

Một chuỗi sự cố điển hình:

```text
Test A: mở mockStatic(FeeSchedule.class)
    ↓
Test A: stub FeeSchedule.rateBps() = 500
    ↓
Test A: quên close()
    ↓
Test B: chạy trên cùng worker thread
    ↓
Test B: gọi FeeSchedule.rateBps() và nhận mock thay vì code thật
    ↓
Test B: FAIL khó hiểu hoặc PASS sai mục tiêu
```

Việc rò rỉ **không nhất thiết xảy ra ở mọi lần chạy**: JUnit có thể dùng các thread khác nhau, đổi thứ tự test hoặc chạy riêng một test. Chính tính phụ thuộc môi trường này khiến lỗi khó tìm.

### Tại sao phạm vi khác với mock thông thường?

| Đặc điểm | `@Mock` / `mock(Port.class)` | `MockedStatic<T>` | `MockedConstruction<T>` |
|---|---|---|---|
| Đối tượng được điều khiển | Một instance mock | Lời gọi static trên một class | Lệnh tạo instance qua constructor của class |
| Điểm kích hoạt | Khi SUT dùng tham chiếu mock | Khi lời gọi static diễn ra trong scope | Khi `new Type(...)` diễn ra trong scope |
| Vòng đời nên dùng | Theo từng test/fixture | **Mở và đóng trong một scope rõ ràng** | **Mở và đóng trong một scope rõ ràng** |
| Rủi ro khi không đóng | Không có cùng cơ chế đăng ký static/constructor theo thread | Có thể ảnh hưởng lời gọi của test sau trên cùng thread | Có thể chặn constructor của test sau trên cùng thread |
| Cách giải phóng | Không cần `close()` cho mock instance thường | `close()` | `close()` |

`MockedStatic` và `MockedConstruction` đều là các bộ điều khiển có thể đóng. Trong bài này, **đóng scope** có nghĩa là ngừng áp dụng interception do bộ điều khiển ấy đăng ký; nó không đồng nghĩa xóa mọi trạng thái static thực sự của ứng dụng.

## 2. Nguyên tắc mặc định: `try-with-resources`

Cách an toàn, ngắn và dễ đọc nhất là tạo phạm vi ngay sát hành động đang kiểm thử:

```java
try (MockedStatic<FeeSchedule> mocked =
         Mockito.mockStatic(FeeSchedule.class)) {
    // Given: chỉ cấu hình fake trong scope này.
    // When: gọi SUT thật.
    // Then: assertion và verification trước khi đóng scope.
}
// close() được gọi tự động ở đây.
```

Trong Java, `try-with-resources` tự gọi `close()` khi rời khối, kể cả khi:

- Assertion của JUnit thất bại bằng `AssertionError`.
- SUT ném một ngoại lệ không mong muốn.
- Khối `try` kết thúc sớm bằng `return` hoặc ngoại lệ.

Điều này giúp một test thất bại **không để lại static/constructor mock đang mở** cho test kế tiếp. Đây là lý do nên ưu tiên scope cục bộ thay vì giữ `MockedStatic` trong field static dùng chung cho cả test class.

## 3. Ví dụ đầy đủ: chứng minh hành vi được khôi phục sau `close()`

Ta dùng một hàm static có kết quả thật **xác định**, tránh dựa vào đồng hồ, mạng hay random khi kiểm tra cleanup.

**Mã ứng dụng (Java 17+):**

```java
final class FeeSchedule {
    private FeeSchedule() {}

    static int rateBps() {
        return 200; // 200 basis points = 2%.
    }
}

final class QuoteService {
    long total(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }
        long fee = Math.multiplyExact(subtotal, FeeSchedule.rateBps()) / 10_000;
        return Math.addExact(subtotal, fee);
    }
}
```

`QuoteService` là **SUT thật**. `FeeSchedule` là dependency tĩnh mà ta muốn thay kết quả trong một test. Không cần tạo mock của `QuoteService` vì làm thế sẽ bỏ qua công thức tính giá.

**JUnit 5 + Mockito (inline mock maker):**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class QuoteServiceStaticScopeTest {
    @Test
    void restoresRealStaticBehaviorWhenScopeEnds() {
        QuoteService service = new QuoteService();

        // Trước khi mở scope: hành vi thật, thu phí 2%.
        assertEquals(102_000L, service.total(100_000L));

        try (MockedStatic<FeeSchedule> fees =
                 mockStatic(FeeSchedule.class)) {
            // Trong scope: ép mức phí thành 5%.
            fees.when(FeeSchedule::rateBps).thenReturn(500);

            assertEquals(105_000L, service.total(100_000L));
            fees.verify(FeeSchedule::rateBps);
        }

        // Sau khi đóng scope: trở về phương thức static thật.
        assertEquals(200, FeeSchedule.rateBps());
        assertEquals(102_000L, service.total(100_000L));
    }
}
```

Test này chứng minh **hai điều độc lập**:

1. Khi scope mở, SUT dùng kết quả stub `500 bps` và trả `105_000L`.
2. Khi scope đóng, `FeeSchedule.rateBps()` thực sự trả lại `200 bps`, không còn stub của test.

Trong scope, `fees.verify(FeeSchedule::rateBps)` kiểm tra rằng SUT đã gọi điểm phụ thuộc. **Assertion kết quả** vẫn là bằng chứng chính cho công thức tính tổng; không nên chỉ verify lời gọi mà bỏ qua kết quả.

**Lưu ý:** ví dụ chọn phương thức static trả hằng số để việc kiểm tra sau scope là chắc chắn. Nếu dùng `Instant.now()` hoặc `UUID.randomUUID()`, việc so sánh “giá trị trước và sau phải khác nhau” không phải phương án khẳng định cleanup tốt; hãy dùng một dependency xác định hoặc tách đồng hồ/ID generator để inject.

## 4. Vì sao quên `close()` gây lỗi khó tái hiện?

Ví dụ sau là **mã sai cần tránh**, không phải mẫu test nên sao chép:

```java
// Không nên dùng: scope mở nhưng không bao giờ đóng.
MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class);
fees.when(FeeSchedule::rateBps).thenReturn(500);
assertEquals(105_000L, new QuoteService().total(100_000L));
// Thiếu fees.close().
```

Nếu test khác chạy trên **cùng thread** và gọi `FeeSchedule.rateBps()`, nó có thể tiếp tục thấy kết quả giả. Một test khác cố mở `mockStatic(FeeSchedule.class)` trên chính thread đang giữ đăng ký ấy có thể gặp lỗi dạng:

```text
static mocking is already registered in the current thread
```

Khi gặp lỗi này, đừng vội thêm `reset()` hoặc tạo thêm mock. Hãy kiểm tra nơi scope đã được mở, đường đi ngoại lệ, `@BeforeEach`/`@AfterEach` và việc đóng resource.

Test đang PASS nếu chạy riêng nhưng FAIL khi chạy cùng cả bộ là **dấu hiệu** của khả năng leak hoặc shared state, không phải bằng chứng chắc chắn chỉ có một nguyên nhân. Chẩn đoán phải dựa vào phạm vi được tạo, thread thực tế và nội dung lỗi.

## 5. Assertion thất bại vẫn phải đóng scope

Rò rỉ thường xuất hiện khi người viết test định gọi `close()` **sau mọi assertion**:

```java
// Không an toàn: nếu assertion fail, dòng close sẽ không chạy.
MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class);
fees.when(FeeSchedule::rateBps).thenReturn(500);
assertEquals(105_000L, new QuoteService().total(100_000L));
fees.close();
```

Với `try-with-resources`, Java bảo đảm gọi `close()` khi rời scope:

```java
try (MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class)) {
    fees.when(FeeSchedule::rateBps).thenReturn(500);
    assertEquals(105_000L, new QuoteService().total(100_000L));
}
```

Nếu test cần quản lý thủ công vì một lý do đặc biệt, dùng `try/finally`:

```java
MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class);
try {
    fees.when(FeeSchedule::rateBps).thenReturn(500);
    assertEquals(105_000L, new QuoteService().total(100_000L));
} finally {
    fees.close(); // Kể cả khi phần try bị lỗi.
}
```

Trong một unit test ngắn, `try-with-resources` thường rõ ràng hơn `try/finally`. Hãy dùng cleanup mang tính cấu trúc của ngôn ngữ thay vì hi vọng “test không bao giờ fail ở dòng trước `close()`”.

## 6. `reset()` và `clearInvocations()` không thay thế cho `close()`

Mockito cung cấp một số thao tác trên bộ điều khiển mock static, nhưng chúng phục vụ **mục đích khác**:

| Thao tác | Tác dụng khái quát | Có kết thúc static/constructor mocking scope? |
|---|---|---|
| `mocked.clearInvocations()` | Xóa lịch sử lời gọi đang được ghi nhận | **Không** |
| `mocked.reset()` | Đặt lại trạng thái stubbing/verification của bộ điều khiển mock | **Không** |
| `mocked.close()` | Đóng bộ điều khiển, giải phóng registration của scope | **Có** |
| `try-with-resources` | Tự gọi `close()` khi kết thúc khối | **Có** |

Ví dụ, gọi `fees.reset()` có thể làm stub `500` biến mất nhưng **không** khiến `FeeSchedule.rateBps()` tự chạy code thật trở lại trong scope. Với default answer thông thường, lời gọi chưa stub của phương thức trả `int` có thể nhận `0`.

Đừng coi việc “test không còn dùng mock nữa” là đủ để tắt interception. **Chỉ đóng scope** mới kết thúc đăng ký do `mockStatic` hoặc `mockConstruction` thiết lập.

## 7. `MockedConstruction`: đóng cả phạm vi chặn `new`

Nguy cơ tương tự xuất hiện với **constructor mocking**. Giả sử SUT chưa được thiết kế để inject client mà tự tạo object bằng `new`:

```java
class LegacyMessageClient {
    boolean deliver(String body) {
        throw new UnsupportedOperationException("Real delivery is not allowed here");
    }
}

final class AnnouncementService {
    boolean announce(String body) {
        LegacyMessageClient client = new LegacyMessageClient();
        return client.deliver(body);
    }
}
```

Unit test sau dùng `MockedConstruction<LegacyMessageClient>` để chặn những lần `new LegacyMessageClient()` được thực hiện **trong scope**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

class AnnouncementConstructionScopeTest {
    @Test
    void interceptsConstructionOnlyWithinTheScope() {
        AnnouncementService service = new AnnouncementService();

        try (MockedConstruction<LegacyMessageClient> constructed =
                 mockConstruction(
                     LegacyMessageClient.class,
                     (mock, context) ->
                         when(mock.deliver("HELLO")).thenReturn(true)
                 )) {

            assertTrue(service.announce("HELLO"));

            // constructed() chứa những mock tạo bởi new trong scope.
            assertEquals(1, constructed.constructed().size());
            verify(constructed.constructed().get(0)).deliver("HELLO");
        }

        // Scope đã đóng: new LegacyMessageClient() lại tạo object thật.
        assertThrows(
            UnsupportedOperationException.class,
            () -> service.announce("HELLO")
        );
    }
}
```

`MockedConstruction.constructed()` cho phép đọc danh sách instance mock được tạo trong scope để kiểm tra tương tác nếu đây là một phần hợp đồng. Sau khi đóng, lời gọi `new` không còn bị chặn bởi bộ điều khiển đó.

**Chú ý thiết kế:** không nên viết test chỉ để assert rằng SUT đã gọi `new LegacyMessageClient()` nếu yêu cầu nghiệp vụ không đòi hỏi cách khởi tạo cụ thể. Đây thường là **chi tiết triển khai**, dễ thay đổi khi refactor. Trong ví dụ trên, assertion `assertTrue(service.announce(...))` có ý nghĩa trực tiếp hơn; việc đếm instance được tạo chủ yếu giúp minh họa và chẩn đoán cơ chế.

### Nếu constructor thật gây side effect?

Không mock constructor của mọi class chỉ vì có `new`. Chỉ cân nhắc khi code legacy tạo một client/tài nguyên khó cô lập hoặc khi cần một bước chuyển tiếp trước khi tách dependency. Với thiết kế mới, hãy inject client hoặc factory thay vì buộc unit test dùng bytecode instrumentation.

## 8. Mở scope trong `@BeforeEach`, đóng ở `@AfterEach`

Đôi khi nhiều test trong một lớp dùng chung cách chuẩn bị static mock. JUnit 5 cho phép mở/đóng quanh từng test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class QuoteServiceWithLifecycleTest {
    private MockedStatic<FeeSchedule> fees;

    @BeforeEach
    void openScope() {
        fees = mockStatic(FeeSchedule.class);
    }

    @AfterEach
    void closeScope() {
        if (fees != null) {
            fees.close();
            fees = null;
        }
    }

    @Test
    void quotesWithConfiguredRate() {
        fees.when(FeeSchedule::rateBps).thenReturn(300);
        assertEquals(103_000L, new QuoteService().total(100_000L));
    }

    @Test
    void quotesWithDifferentConfiguredRate() {
        fees.when(FeeSchedule::rateBps).thenReturn(500);
        assertEquals(105_000L, new QuoteService().total(100_000L));
    }
}
```

Mỗi test có bộ điều khiển được mở tại `@BeforeEach` và đóng tại `@AfterEach`; vì thế các stub `300` và `500` không phải chia sẻ trong một mock đang sống xuyên suốt lớp.

Tuy nhiên, cần hiểu các điều kiện của giải pháp này:

- `MockedStatic` có tính **thread-local**; việc sử dụng và đóng scope phải phù hợp với thread sở hữu. Tránh chuyển việc kiểm thử sang background thread rồi cho rằng scope sẽ tự đi theo.
- `@AfterEach` phải đóng resource kể cả khi test FAIL; không được đặt cleanup sau một assertion có thể ném lỗi.
- Nếu setup phức tạp mở nhiều tài nguyên trước khi bị lỗi, nên thiết kế cleanup có khả năng đóng những tài nguyên đã mở, hoặc giữ các scope cục bộ bằng `try-with-resources`.
- **Không** dùng `@BeforeAll` để giữ một `MockedStatic` mở xuyên suốt nhiều test trừ khi có lý do đặc biệt và hiểu rất rõ vòng đời/thread. Với test độc lập, đó thường là lựa chọn rủi ro.

**Khuyến nghị thực hành:** nếu chỉ một hoặc hai test cần mock static, hãy dùng `try-with-resources` **ngay trong từng test**. Nó giúp người đọc thấy chính xác khi nào hành vi giả bắt đầu và kết thúc.

## 9. Thread-local không đồng nghĩa “không thể leak”

Mockito scoped static/constructor mocking thông thường gắn với **thread tạo scope**. Điều này mang hai ý nghĩa đồng thời:

1. Một scope trên thread A **không tự áp dụng** cho lời gọi static/`new` chạy trên thread B.
2. Nếu quên đóng, scope có thể **tiếp tục tồn tại trên chính thread A**, kể cả khi JUnit tái sử dụng thread A để chạy test khác.

| Tình huống | Điều cần lưu ý |
|---|---|
| Hai test tuần tự trên cùng worker thread | Scope bị quên đóng ở test trước có thể tác động test sau |
| JUnit chạy song song trên nhiều thread | Đừng dựa vào thứ tự chạy hoặc cho rằng scope ở một thread áp dụng cho thread kia |
| `CompletableFuture.supplyAsync(...)` gọi static method | Worker thread thường không thuộc scope đã mở ở thread test |
| `new Client()` thực hiện trong thread nền | `MockedConstruction` ở thread test không nhất thiết chặn việc tạo object ở thread nền |
| Chuyển `MockedStatic` cho thread khác để `verify`/`close` | Không an toàn theo hợp đồng thread-local của bộ điều khiển |

Điều này không có nghĩa Mockito “mock static toàn cục” cho mọi test trong process. Rủi ro leak tập trung vào **lifetime/ownership** của scope theo thread, cùng những side effect thật có thể phát sinh. Vì vậy, việc giảm test parallelism chỉ để che lỗi cleanup không phải cách sửa gốc.

Nếu SUT có logic bất đồng bộ, hãy cân nhắc inject `Clock`, `Supplier`, factory hoặc client interface để mock được **tham chiếu** thực sự truyền vào tác vụ, thay vì dựa vào registration static gắn với thread.

## 10. Cleanup không phải rollback mọi trạng thái toàn cục

Giả sử một class có biến static mutable hoặc phương thức thật ghi vào cache chung. `close()` chỉ kết thúc **can thiệp mocking của Mockito**; nó **không tự khôi phục** mọi thay đổi của ứng dụng:

```java
final class GlobalFlags {
    static boolean maintenance;
}
```

Nếu test thay `GlobalFlags.maintenance = true`, đóng một `MockedStatic` khác không đặt `maintenance` trở về `false`. Cần tự cô lập/reset trạng thái này trong fixture, hoặc thiết kế để trạng thái không nằm trong biến static dùng chung.

Tương tự, nếu static mock được tạo với kiểu default answer cho phép **gọi phương thức thật** trong các trường hợp chưa stub, những side effect của code thật không được Mockito tự hoàn tác. `try-with-resources` xử lý lifetime của interception, chứ không thay thế cơ chế cleanup file, transaction, thread pool hay tài nguyên mạng thật.

## 11. Thiết kế tránh phụ thuộc vào mock static/constructor

Giải pháp dài hạn thường là đưa chỗ cần kiểm soát thành dependency tường minh. Ví dụ bỏ việc gọi `FeeSchedule.rateBps()` bên trong calculator:

```java
interface FeeRateProvider {
    int rateBps();
}

final class StaticFeeRateAdapter implements FeeRateProvider {
    @Override
    public int rateBps() {
        return FeeSchedule.rateBps();
    }
}

final class InjectableQuoteService {
    private final FeeRateProvider rates;

    InjectableQuoteService(FeeRateProvider rates) {
        this.rates = rates;
    }

    long total(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }
        return Math.addExact(
            subtotal,
            Math.multiplyExact(subtotal, rates.rateBps()) / 10_000
        );
    }
}
```

Test dùng một mock interface:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class InjectableQuoteServiceTest {
    @Test
    void calculatesUsingInjectedFeeProvider() {
        FeeRateProvider rates = mock(FeeRateProvider.class);
        when(rates.rateBps()).thenReturn(500);
        InjectableQuoteService service = new InjectableQuoteService(rates);

        assertEquals(105_000L, service.total(100_000L));
    }
}
```

Mock interface không cần `MockedStatic`, không yêu cầu test quản lý scope instrumentation, và có thể được truyền theo tác vụ nếu thiết kế concurrency phù hợp. Đổi lại, production phải có thêm interface và adapter/wiring. Lựa chọn này đáng cân nhắc khi static API là **phụ thuộc môi trường hoặc có side effect**; không cần bọc mọi phép toán thuần như `Math.max`.

Với constructor, một `ClientFactory` hoặc `Supplier<LegacyMessageClient>` cũng có thể giúp SUT nhận dependency thay vì tự gọi `new`. Nếu tác vụ được chạy ở worker thread, factory được truyền tường minh sẽ dễ kiểm soát hơn constructor mocking có scope theo thread.

## 12. Checklist tránh rò rỉ khi dùng Mockito scoped mocks

Trước khi hoàn thành một test sử dụng `mockStatic` hoặc `mockConstruction`, hãy kiểm tra:

1. **Scope nằm ở đâu?** Nó chỉ bao quanh Arrange/Act/Assert cần thiết, hay kéo dài sang test khác?
2. **Ai sở hữu resource?** Một biến cục bộ trong `try-with-resources` hay field có cleanup rõ ở `@AfterEach`?
3. **Có đường đi lỗi trước khi đóng không?** Assertion FAIL, ngoại lệ từ SUT và setup thất bại không được để lại scope đang mở.
4. **SUT có chạy đúng thread không?** Mock đã mở ở thread test có thể không áp dụng trong executor.
5. **Có mở scope thứ hai cho cùng class trước khi scope đầu đóng không?** Điều đó có thể tạo lỗi registration.
6. **Test có kiểm tra kết quả SUT thật không?** Stubbing và verify không thay thế assertion nghiệp vụ.
7. **Có cần giữ mọi lời gọi static/constructor trong mock không?** Nếu không, dependency injection sẽ giảm sự phụ thuộc vào cơ chế instrumentation.
8. **Cleanup có bao gồm trạng thái ngoài Mockito không?** File, cache static mutable hoặc transaction thật cần chính sách dọn dẹp riêng.

Một thử nghiệm chẩn đoán hữu ích trong môi trường học tập: cố tình bỏ `close()` ở một test nhỏ, chạy lại hai test có cùng static class trên cùng thread và quan sát lỗi hoặc sai kết quả; **sau đó khôi phục `try-with-resources` ngay**. Không đưa đoạn code cố tình leak vào test suite chính thức.

## 13. Tự kiểm tra kiến thức

**Câu 1.** Vì sao `try (MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class)) { ... }` an toàn hơn viết `fees.close()` sau assertion?

**Đáp án:** `try-with-resources` bảo đảm đóng scope cả khi assertion thất bại hoặc SUT ném ngoại lệ. `close()` đặt sau assertion có thể bị bỏ qua.

**Câu 2.** Sau khi `fees.reset()`, `FeeSchedule.rateBps()` có tự động gọi phương thức thật không?

**Đáp án:** Không. `reset()` đặt lại trạng thái mock, không kết thúc đăng ký static mocking. Cần `close()` để rời scope.

**Câu 3.** `MockedConstruction<LegacyMessageClient>` có tiếp tục chặn `new LegacyMessageClient()` sau khi ra khỏi `try-with-resources` không?

**Đáp án:** Không. Scope đã đóng sẽ ngừng interception do bộ điều khiển đó áp dụng; constructor thật có thể hoạt động lại.

**Câu 4.** Tại sao test A quên đóng `MockedStatic` có thể chỉ ảnh hưởng test B khi chúng chạy trên cùng worker thread?

**Đáp án:** Static mocking của Mockito có phạm vi gắn với thread tạo scope. Thread khác không tự kế thừa registration ấy; cùng thread có thể giữ scope nếu chưa đóng.

**Câu 5.** Sau khi đóng `MockedStatic`, biến `GlobalFlags.maintenance` do test tự gán có tự quay về giá trị cũ không?

**Đáp án:** Không. Đóng scoped mock không rollback trạng thái mutable toàn cục của ứng dụng. Cần cleanup riêng hoặc thiết kế loại bỏ trạng thái chia sẻ.

**Câu 6.** Khi nào nên thay `mockConstruction` bằng factory được inject?

**Đáp án:** Khi SUT cần hoạt động ở nhiều thread, việc kiểm tra constructor là chi tiết triển khai dễ vỡ, hoặc muốn test không phụ thuộc vào inline instrumentation. Factory/interface giúp ranh giới được kiểm soát trực tiếp hơn.

### Ghi nhớ

- `MockedStatic` và `MockedConstruction` là **scope cần đóng**, không phải mock instance thông thường.
- Dùng **`try-with-resources`** cho từng test là cách mặc định an toàn nhất; `finally` hoặc `@AfterEach` chỉ nên dùng khi cần quản lý vòng đời khác và vẫn phải đóng đầy đủ.
- `reset()`, `clearInvocations()` và bỏ tham chiếu Java **không** thay thế `close()`.
- Scoped mocking thường gắn với **thread**; quên đóng có thể làm bẩn các test sau trên cùng thread, trong khi code chạy ở thread khác có thể không nhận được stub.
- Đóng scope trả quyền thực thi static/constructor về trạng thái bình thường nhưng **không tự hoàn tác** side effect và global state của ứng dụng.
- Ưu tiên assertion trên **SUT thật**, verify những tương tác có ý nghĩa và cân nhắc inject adapter/factory khi mock static hoặc constructor trở nên phức tạp.
