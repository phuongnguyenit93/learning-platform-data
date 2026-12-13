# Phân biệt cơ chế subclass và inline trong bối cảnh mocking

Khi viết unit test Java bằng Mockito, ta thường bắt đầu bằng `mock(SomeDependency.class)` hoặc `@Mock`. Cú pháp gần như giống nhau, nhưng **cách Mockito tạo và điều khiển mock** có thể khác nhau tùy cơ chế (*mock maker*) được chọn. Hai cơ chế đáng hiểu nhất là **subclass** và **inline**.

Sự khác biệt này ảnh hưởng trực tiếp đến khả năng mock class `final`, method `final`, lời gọi `static` và constructor; đồng thời giải thích vì sao một bộ test chạy tốt trên JVM này lại có thể gặp lỗi cấu hình trên JVM khác. Hiểu cơ chế giúp ta chọn môi trường kiểm thử phù hợp mà không lạm dụng những cách mock can thiệp sâu vào bytecode.

> **Phạm vi:** Bài viết nói về cơ chế tạo mock trong Mockito/Byte Buddy, không phải từ khóa `inline` của ngôn ngữ khác. Dù dùng cơ chế nào, mục tiêu vẫn là **chạy logic cần kiểm thử thật, cô lập những phụ thuộc có tác dụng phụ và verify tương tác vừa đủ**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích subclass mock maker tạo lớp con để chặn lời gọi phương thức như thế nào.
2. Giải thích inline mock maker sử dụng cơ chế instrumentation của JVM để can thiệp bytecode và vì sao hỗ trợ `final`.
3. So sánh khả năng và giới hạn của hai cơ chế đối với class, method, static và constructor.
4. Xác định cơ chế mặc định theo dòng phiên bản Mockito và biết cách chọn cơ chế phù hợp.
5. Nhận diện vấn đề Java agent/Byte Buddy trong môi trường kiểm thử, đặc biệt khi dùng JDK 21 trở lên.
6. Chọn thiết kế có ranh giới rõ ràng trước khi dùng static mocking hoặc constructor mocking để kiểm thử mã cũ.

## 2. Mock maker nằm ở đâu trong một unit test?

**Test double** là đối tượng thay thế được dùng trong kiểm thử, có thể đóng vai trò stub, mock, fake hoặc spy. **Mock maker** là cơ chế kỹ thuật mà Mockito sử dụng để tạo và vận hành đối tượng mock. Hai khái niệm thuộc hai cấp khác nhau:

- `when(gateway.load()).thenReturn(value)` là **stubbing**: quyết định phản hồi của phụ thuộc.
- `verify(gateway).send(command)` là **verification**: kiểm tra tương tác quan trọng đã diễn ra.
- **Subclass/inline** quyết định Mockito **có thể chặn các lời gọi đó bằng cách nào**; chúng không thay đổi ý nghĩa nghiệp vụ của các assertion.

```mermaid
flowchart TD
    T["JUnit test: mock(), when(), verify()"] --> M["Mockito: MockMaker"]
    M --> S["Subclass maker"]
    M --> I["Inline maker"]
    S --> SC["Sinh lớp con và override method"]
    I --> BC["Instrumentation / biến đổi bytecode"]
    SC --> R["Mock ghi nhận lời gọi và trả phản hồi"]
    BC --> R
```

Trong cả hai trường hợp, khi code thật gọi tới một phương thức đã được Mockito kiểm soát, mock có thể trả giá trị đã stub, ném ngoại lệ hoặc ghi nhận lời gọi để verify sau đó. Khác biệt nằm ở **những loại phương thức/lớp mà cơ chế chặn được**.

## 3. Subclass mock maker: sinh lớp con và override

Với cách tiếp cận subclass, Mockito (thông qua cơ chế sinh mã như Byte Buddy) tạo ra một kiểu mới kế thừa kiểu cần mock. Những phương thức có thể override sẽ được thay bằng phần triển khai chuyển lời gọi đến bộ xử lý mock của Mockito.

Ví dụ khái niệm:

```java
class PriceGateway {
    long priceOf(String sku) {
        return 100L;
    }
}

// Chỉ để minh họa ý tưởng, không phải mã do Mockito xuất ra.
class GeneratedPriceGatewayMock extends PriceGateway {
    @Override
    long priceOf(String sku) {
        // Mockito ghi nhận lời gọi rồi trả dữ liệu được stub.
        return 250L;
    }
}
```

Do dựa trên kế thừa và override, subclass có hai giới hạn tự nhiên của Java:

1. Không thể kế thừa **class `final`**, nên không thể tạo mock của class đó bằng cách subclass.
2. Không thể override **method `final`**, nên không thể stub/verify method này bằng cơ chế override thông thường, kể cả khi class chứa nó không phải `final`.

Phương thức `static` không phải phương thức instance được override; constructor cũng không phải phương thức được kế thừa theo cách này. Vì vậy **subclass maker không cung cấp scoped static mocking hay constructor mocking** như các API inline tương ứng.

Subclass vẫn đáp ứng rất tốt các nhu cầu thông thường: mock interface, mock class không `final`, stub phản hồi của dependency và verify những lời gọi tới phương thức có thể override. Khi môi trường không hỗ trợ instrumentation mà các dependency cần mock đều thuộc nhóm này, subclass có thể là lựa chọn thực tế.

## 4. Inline mock maker: can thiệp bytecode qua JVM instrumentation

**Inline mock maker** sử dụng khả năng **instrumentation** của JVM để biến đổi mã bytecode của lớp/phương thức và gắn cơ chế xử lý lời gọi của Mockito. Bởi không chỉ dựa trên việc tạo lớp con rồi override, inline có thể mock cả class `final` và method `final`.

Trong thực tế Mockito inline có thể kết hợp instrumentation **với subclass ở một số tình huống**. Vì thế, không nên hiểu tên “inline” theo nghĩa tuyệt đối là “không bao giờ tạo subclass”; điểm quyết định là nó có thể can thiệp vào mã của kiểu gốc để xử lý những lời gọi mà Java không cho phép override thông thường.

Inline còn cung cấp các API mở rộng để chặn **static method** và **lời gọi constructor** trong một phạm vi kiểm thử được giới hạn. Những khả năng này rất hữu ích với thư viện bên thứ ba hoặc mã legacy khó thay đổi, nhưng thường mang nhiều chi phí và rủi ro bảo trì hơn việc inject interface bình thường.

Đổi lại, inline phụ thuộc vào khả năng instrumentation/Java agent của JVM, nên cấu hình môi trường test cần được chú ý. Nó cũng **không hỗ trợ mọi trường hợp**: chẳng hạn method `native` không có bytecode Java để instrument theo cách thông thường; một số loại/method của JDK và một số cấu hình mock nâng cao có hạn chế riêng.

## 5. Bảng so sánh subclass và inline

| Khía cạnh | Subclass mock maker | Inline mock maker |
| --- | --- | --- |
| Cơ chế chủ đạo | Sinh lớp con, override các method có thể override | Instrument/retransform bytecode; có thể kết hợp subclass |
| Mock interface | Có | Có |
| Mock class thông thường, không `final` | Có | Có |
| Mock **class `final`** | Không | Có, nếu kiểu/JVM được hỗ trợ |
| Stub/verify **method `final`** | Không qua override | Có, trong phạm vi hỗ trợ |
| Mock phương thức `static` qua `mockStatic` | Không | Có, trong scope kiểm thử |
| Mock lời gọi `new` qua `mockConstruction` | Không | Có, trong scope kiểm thử |
| Phụ thuộc Java instrumentation/agent | Không cần cho cơ chế override thông thường | Có |
| Môi trường JVM bị hạn chế agent | Thường thuận tiện hơn nếu các kiểu cần mock không `final` | Có thể cần cấu hình thêm hoặc không khả dụng |
| Nguy cơ ràng buộc test vào triển khai | Có nếu verify quá chi tiết | Tăng nếu lạm dụng mock static/constructor |

Lưu ý: bảng tóm tắt **cơ chế chuẩn của Mockito**, không đảm bảo mọi class thuộc JDK hay mọi thư viện native đều có thể mock. Phải xét phiên bản Mockito, Byte Buddy, JDK và cách ứng dụng chạy test.

### Lịch sử mặc định theo phiên bản

- Ở các dòng Mockito **trước 5**, subclass là cơ chế mặc định trong cấu hình thông thường; inline được bật qua cấu hình hoặc artifact phù hợp ở những phiên bản có hỗ trợ.
- Từ **Mockito 5.0**, **inline trở thành mock maker mặc định**. Với dự án Mockito 5 chạy trên JVM tương thích, thường không phải thêm dependency `mockito-inline` chỉ để mock class `final`.
- Một số dự án vẫn chủ động chọn subclass khi chỉ mock interface/class không `final` và muốn tránh yêu cầu instrumentation. Trước khi sửa cấu hình, hãy kiểm tra phiên bản và mock maker thực tế đang được kích hoạt.

Việc nâng Mockito không tự động làm mọi API legacy trở nên có thiết kế tốt hơn. Khả năng mock thêm kiểu là một công cụ hỗ trợ, không phải lý do để bỏ qua interface và dependency injection.

## 6. Ví dụ: vì sao subclass không mock được class `final`?

Xét mã Java 17+ sau. `ExchangeRateClient` đại diện cho dependency gọi dịch vụ tỷ giá bên ngoài; thân phương thức được rút gọn để tập trung vào bài học:

```java
final class ExchangeRateClient {
    final long vndPerUsd() {
        // Trong production, chỗ này có thể gọi HTTP API thật.
        return 25_000L;
    }
}

final class PriceConverter {
    private final ExchangeRateClient rates;

    PriceConverter(ExchangeRateClient rates) {
        this.rates = rates;
    }

    long convertUsdToVnd(long amountUsd) {
        if (amountUsd < 0) {
            throw new IllegalArgumentException("Số tiền không được âm");
        }
        return Math.multiplyExact(amountUsd, rates.vndPerUsd());
    }
}
```

Với Mockito 5 ở cấu hình inline mặc định, ta có thể mock dependency `final` và kiểm tra logic chuyển đổi:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PriceConverterTest {
    @Mock
    ExchangeRateClient rates;

    @Test
    void chuyenDoiTheoTyGiaDuocStub() {
        when(rates.vndPerUsd()).thenReturn(25_500L);
        PriceConverter converter = new PriceConverter(rates);

        long actual = converter.convertUsdToVnd(2);

        assertEquals(51_000L, actual);
        verify(rates).vndPerUsd();
    }

    @Test
    void tienAmBiTuChoiTruocKhiGoiTyGia() {
        PriceConverter converter = new PriceConverter(rates);

        assertThrows(
            IllegalArgumentException.class,
            () -> converter.convertUsdToVnd(-2)
        );
        verifyNoInteractions(rates);
    }
}
```

**Điều gì thay đổi nếu chọn subclass?** Việc tạo `@Mock ExchangeRateClient` sẽ không thành công vì class này là `final`. Đây là **giới hạn cơ chế tạo mock**, không phải lỗi của phép tính trong `PriceConverter`. Tương tự, nếu class không `final` nhưng `vndPerUsd()` là method `final`, subclass không thể chặn method đó bằng override.

Giải pháp thiết kế lâu dài thường là đưa một interface phù hợp với service vào ranh giới I/O:

```java
interface ExchangeRateProvider {
    long vndPerUsd();
}

final class HttpExchangeRateClient implements ExchangeRateProvider {
    @Override
    public long vndPerUsd() {
        // Gọi API tỷ giá thật trong adapter ở production.
        return 25_000L;
    }
}

// PriceConverter nhận ExchangeRateProvider qua constructor.
// Trong unit test: ExchangeRateProvider rates = mock(ExchangeRateProvider.class);
```

Một mock của `ExchangeRateProvider` là interface có thể được tạo bằng cả subclass lẫn inline. Cách thiết kế này giúp test không phụ thuộc việc adapter thật có `final` hay không. Tuy vậy, nếu dependency thuộc thư viện bên thứ ba không thể sửa, inline là giải pháp thực dụng.

## 7. Static mocking: khả năng mở rộng của inline

Mock lời gọi `static` là trường hợp subclass không giải quyết được bằng override. Mockito cung cấp `mockStatic(...)` để thiết lập và verify lời gọi static **trong phạm vi hiện hành**.

Ví dụ minh họa:

```java
import java.util.UUID;

final class OrderIds {
    static String next() {
        return UUID.randomUUID().toString();
    }
}

final class BookingService {
    String createBookingId() {
        return "B-" + OrderIds.next();
    }
}
```

Unit test sử dụng `MockedStatic`:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class BookingServiceTest {
    @Test
    void taoMaTheoGiaTriDaKiemSoat() {
        try (MockedStatic<OrderIds> ids = mockStatic(OrderIds.class)) {
            ids.when(OrderIds::next).thenReturn("TEST-42");

            assertEquals("B-TEST-42",
                    new BookingService().createBookingId());
            ids.verify(OrderIds::next);
        }
    }
}
```

`MockedStatic` cần được **đóng bằng `try-with-resources`**. Mockito giới hạn scoped static mock theo thread hiện tại; không nên giả định mock static ở một thread sẽ tự áp dụng cho tác vụ được chuyển sang thread khác. Scope được đóng sẽ trả lại hành vi bình thường của lời gọi static.

Nếu liên tục phải mock `OrderIds.next()`, thiết kế dễ kiểm thử hơn có thể là inject `Supplier<String>` hoặc `OrderIdGenerator`. Khi đó test chỉ truyền generator cố định mà không cần đổi bytecode của static method.

**Không phải tất cả static method đều nên mock.** Các hàm thuần như `Math.max(...)` có thể dùng thật; thao tác định danh/ngày giờ có thể được thiết kế thành dependency có thể kiểm soát. Chỉ chọn static mocking khi nó giải quyết một ràng buộc thực tế, nhất là khi đang làm việc với mã legacy.

## 8. Constructor mocking: can thiệp lời gọi `new`

Với inline, `mockConstruction(...)` cho phép chặn việc tạo đối tượng thuộc một class trong scope. Ví dụ sau minh họa một service cũ tự tạo gateway:

```java
class LegacyTransport {
    String readStatus() {
        return "LIVE";
    }
}

final class LegacyStatusService {
    String load() {
        return new LegacyTransport().readStatus();
    }
}
```

Trong test:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.when;

class LegacyStatusServiceTest {
    @Test
    void thayDoiKetQuaTuDependencyDuocTaoNoiBo() {
        try (MockedConstruction<LegacyTransport> mocked =
                mockConstruction(
                    LegacyTransport.class,
                    (mock, context) ->
                        when(mock.readStatus()).thenReturn("READY")
                )) {
            assertEquals("READY", new LegacyStatusService().load());
            assertEquals(1, mocked.constructed().size());
        }
    }
}
```

Đây là giải pháp hữu dụng khi chưa thể thay đổi code cũ, nhưng test giờ phụ thuộc vào chi tiết “service gọi `new LegacyTransport()`”. Nếu refactor service để nhận gateway qua constructor, test constructor mocking sẽ phải đổi dù nghiệp vụ không thay đổi. **Constructor injection thường là hướng dài hạn dễ bảo trì hơn**.

## 9. Cách chọn hoặc cấu hình mock maker

### 9.1. Chọn mặc định bằng cấu hình Mockito

Trong các phiên bản Mockito hỗ trợ cơ chế này, có thể chỉ định mock maker qua resource có đường dẫn tương đối:

```text
src/test/resources/mockito-extensions/org.mockito.plugins.MockMaker
```

Nội dung file là **một dòng**, chọn **một** giá trị:

```text
mock-maker-subclass
```

Hoặc:

```text
mock-maker-inline
```

Đây là **minh họa cấu hình**, không yêu cầu tạo cả hai file. Một project nên chọn mock maker mặc định rõ ràng; chú ý các dependency test khác cũng có thể cung cấp resource `mockito-extensions` và gây tranh chấp cấu hình classpath. Với Mockito 5, inline đã là mặc định nên thường không cần thêm resource để bật lại chính nó.

### 9.2. Chọn cho một mock cụ thể

Mockito còn cung cấp các hằng `MockMakers.INLINE`, `MockMakers.SUBCLASS` và `MockMakers.PROXY` (loại proxy chỉ hỗ trợ interface). Khi cần thiết, có thể chọn cơ chế cho một instance mock:

```java
import org.mockito.MockMakers;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

ExchangeRateProvider rates = mock(
        ExchangeRateProvider.class,
        withSettings().mockMaker(MockMakers.SUBCLASS)
);
```

Ví dụ này chỉ hợp lệ vì `ExchangeRateProvider` là interface. Chọn `MockMakers.SUBCLASS` **không** biến class `final` thành mockable. Việc lựa chọn theo từng mock cũng không tự thay đổi cơ chế đang dùng cho `mockStatic` hay `mockConstruction`.

### 9.3. Phiên bản và dependency

Khi cấu hình JUnit 5, `mockito-core` là thư viện cung cấp cơ chế mock; `mockito-junit-jupiter` cung cấp tích hợp `@ExtendWith(MockitoExtension.class)`. Cần đảm bảo các phiên bản tương thích, nhất là với Byte Buddy và JVM. Nếu dự án dùng Mockito 5, không nên máy móc sao chép hướng dẫn cũ buộc phải cài thêm `mockito-inline` như thời Mockito 2–4.

## 10. Inline và Java agent trên JDK hiện đại

Inline cần khả năng **instrumentation** của JVM. Trong một số môi trường, Mockito/Byte Buddy có thể tự gắn agent lúc chạy test. Tuy nhiên, từ **JDK 21**, cơ chế gắn agent động bị siết chặt và có thể phát sinh cảnh báo; trong môi trường hạn chế attach, inline có thể khởi tạo thất bại.

Thông điệp thường gặp có thể đề cập `Byte Buddy agent`, `dynamic agent loading` hoặc lỗi kiểu `Could not initialize inline Byte Buddy mock maker`. Không nên kết luận ngay rằng code test sai; cần kiểm tra lần lượt:

1. Test thực sự chạy trên JDK nào, Mockito phiên bản nào và mock maker nào đang hoạt động?
2. JVM cho phép instrumentation/agent không? Có đang chạy trong môi trường hạn chế attach hoặc runtime đặc biệt không?
3. Byte Buddy, Mockito và JDK có tương thích nhau không? Có dependency test cũ xung đột trên classpath không?
4. Dự án có cần khả năng inline không? Nếu chỉ mock interface hoặc class không `final`, có thể chọn subclass; nếu cần inline, cấu hình agent ngay khi JVM test khởi động.

### Ví dụ gắn Mockito agent khi chạy Gradle test

Đoạn minh họa `build.gradle.kts` (Gradle Kotlin DSL) dưới đây giả định đã có cấu hình JUnit 5. **Đổi giá trị version cho khớp bộ dependency thực tế của dự án**:

```kotlin
val mockitoVersion = "5.22.0" // Phiên bản ví dụ, thay theo dự án.
val mockitoAgent by configurations.creating

dependencies {
    testImplementation("org.mockito:mockito-junit-jupiter:$mockitoVersion")
    mockitoAgent("org.mockito:mockito-core:$mockitoVersion") {
        isTransitive = false
    }
}

tasks.withType<Test>().configureEach {
    jvmArgs("-javaagent:" + mockitoAgent.asPath)
}
```

Tham số `-javaagent` yêu cầu JVM nạp agent khi khởi động test, tránh phụ thuộc hoàn toàn vào việc attach động ở runtime. Đối với build dùng cache hoặc cấu hình phức tạp, nên áp dụng cách truyền tham số qua `CommandLineArgumentProvider` theo hướng dẫn của Gradle/Mockito để đảm bảo tính di chuyển của task. Ví dụ trên dành cho mục đích hiểu cơ chế, không phải cấu hình duy nhất.

Một vài môi trường như Android hoặc một số JVM đặc thù không hỗ trợ inline như JVM desktop/server thông thường. Với các môi trường này, cần dùng mock maker và thư viện test tương thích với nền tảng, hoặc chuyển việc kiểm thử sang JVM phù hợp khi bài test không đòi hỏi runtime Android.

## 11. Các lỗi điển hình và cách xử lý

| Hiện tượng | Nguyên nhân cần xem xét | Hướng xử lý |
| --- | --- | --- |
| Mockito báo không mock được `final class` | Subclass maker đang được chọn hoặc Mockito quá cũ | Kiểm tra version/mock maker; cân nhắc inline hoặc interface |
| Stub method `final` không có tác dụng | Cơ chế subclass không override được method | Chọn inline nếu cần và JVM hỗ trợ; ưu tiên refactor dependency |
| `mockStatic(...)` hoặc `mockConstruction(...)` không chạy | Chưa dùng inline hoặc môi trường instrumentation không khả dụng | Kiểm tra mock maker/agent/JVM, giới hạn scope |
| Cảnh báo dynamic agent loading trên JDK 21+ | JVM cảnh báo việc attach agent động | Cấu hình `-javaagent` cho test khi phù hợp |
| Inline maker khởi tạo lỗi | JVM không cho attach/instrumentation hoặc version không tương thích | Xem stack trace, kiểm tra Mockito/Byte Buddy/JDK và cấu hình agent |
| Static mock ảnh hưởng test khác hoặc bị báo đã đăng ký | Scope `MockedStatic` chưa được đóng hoặc dùng sai thread | Dùng `try-with-resources`, giới hạn phạm vi |
| Test đỏ sau khi đổi cách tạo object | Test phụ thuộc constructor mocking hoặc chi tiết implement | Xem lại ranh giới inject và kiểm thử hành vi quan sát được |

Đừng xử lý mọi lỗi bằng cách thêm cờ JVM không rõ tác dụng hay tắt cảnh báo. Hãy đọc stack trace, xác nhận giới hạn của môi trường test rồi chọn cơ chế đáp ứng nhu cầu thực sự.

## 12. Chọn cơ chế theo nhu cầu kiểm thử

Một số tình huống thường gặp:

| Bối cảnh | Cách tiếp cận phù hợp |
| --- | --- |
| Service gọi `PaymentGateway` qua interface | Mock interface; subclass hoặc inline đều đáp ứng |
| Service phụ thuộc class `final` từ thư viện không thể sửa | Cân nhắc inline để stub/verify method; giữ test ở mức hợp đồng |
| Dự án chỉ có các collaborator không `final`, JVM cấm instrumentation | Subclass có thể đủ dùng |
| Code legacy dùng static factory hoặc tự `new` HTTP client | Inline static/constructor mocking có thể giúp kiểm thử tạm thời; refactor injection khi có cơ hội |
| Service cần thời gian cố định | Truyền `java.time.Clock` và dùng `Clock.fixed(...)`, không mặc định mock static thời gian |
| Muốn chứng minh SQL, HTTP hay SMTP thật chạy đúng | Integration/contract test tương ứng; cả hai mock maker đều không thay thế bằng chứng này |

**Bài tập tự kiểm tra:** Cho ba test cần thực hiện trên Java 17:

1. Stub một `UserRepository` là interface để kiểm tra xử lý người dùng không tồn tại.
2. Stub một `final class LegacyApiClient` do thư viện bên thứ ba cung cấp.
3. Thay `static String SessionIds.next()` trong một test về tạo phiên.

Hãy thử chọn cơ chế tối thiểu cho từng trường hợp. Trường hợp (1) dùng được cả subclass lẫn inline; trường hợp (2) thường cần inline nếu không có adapter thay thế; trường hợp (3) cần scoped static mocking của inline nếu chưa refactor được. Sau đó tự hỏi: **test có đang xác minh hành vi người dùng nhận được hay đang kiểm tra một đường gọi nội bộ vô tình xuất hiện?**

## 13. Ghi nhớ khi thực hành Mockito

Subclass mock maker dựa trên **kế thừa và override**, phù hợp với interface và class/method cho phép override. Inline mock maker dựa trên **instrumentation bytecode**, hỗ trợ thêm `final`, scoped static mocking và constructor mocking nhưng cần môi trường JVM thích hợp. Từ Mockito 5, inline là cơ chế mặc định; khi chạy JDK hiện đại, việc cấu hình Java agent đúng cách có thể là yếu tố quyết định.

Dù cơ chế nào được chọn, hãy tiếp tục ưu tiên **thiết kế dễ kiểm thử**: phụ thuộc được truyền qua constructor, interface ở ranh giới I/O, stubbing có chủ đích, verify tương tác nghiệp vụ vừa đủ và integration test cho các kết nối thật. Mock maker giúp bài test chạy được; một hợp đồng kiểm thử rõ ràng mới giúp bài test đáng tin khi refactor.

### Tài liệu tham khảo

- [Mockito — hướng dẫn chính thức về inline mock maker, mock static/constructor và Java agent](https://javadoc.io/static/org.mockito/mockito-core/5.22.0/org.mockito/org/mockito/Mockito.html).
- [Mockito — `MockMakers.INLINE`, `SUBCLASS` và `PROXY`](https://javadoc.io/static/org.mockito/mockito-core/5.22.0/org.mockito/org/mockito/MockMakers.html).
- [OpenJDK JEP 451 — chuẩn bị hạn chế tải agent động](https://openjdk.org/jeps/451).
