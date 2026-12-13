# Giảm phụ thuộc vào static, singleton và trạng thái toàn cục

> **Thiết kế dễ kiểm thử — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Unit test sẽ khó cô lập khi một lớp tự tìm phụ thuộc qua phương thức `static`, lấy đối tượng từ singleton hoặc đọc/ghi trạng thái dùng chung. Những lời gọi đó che giấu cộng tác viên thật của SUT, khiến test phải dựa vào môi trường hoặc thứ tự chạy. Bài này trình bày cách nhận diện phụ thuộc ẩn, đưa chúng thành phụ thuộc tường minh, rồi dùng constructor injection, adapter, fake và Mockito để kiểm thử hành vi một cách ổn định.

## 1. Vì sao phụ thuộc ẩn làm test khó kiểm soát?

Một lớp dễ kiểm thử thường nhận được những cộng tác viên mà nó cần từ bên ngoài. Khi lớp tự tìm hoặc tự tạo các cộng tác viên, chữ ký phương thức có thể trông đơn giản nhưng hành vi lại phụ thuộc vào môi trường bên ngoài.

Ví dụ, một dịch vụ báo giá có thể gọi trực tiếp:

```java
final class QuoteService {
    Quote create(String currency, BigDecimal amount) {
        BigDecimal rate = ExchangeRates.getInstance().rateFor(currency);
        String id = UUID.randomUUID().toString();
        Instant createdAt = Instant.now();
        return new Quote(id, createdAt, amount.multiply(rate));
    }
}
```

Trong ví dụ này, ba phụ thuộc không xuất hiện trong constructor hoặc tham số:

- `ExchangeRates.getInstance()` truy cập một singleton có thể kết nối tới dịch vụ hoặc dữ liệu dùng chung.
- `UUID.randomUUID()` tạo giá trị mới ở mỗi lần gọi, khiến kết quả khó dự đoán chính xác.
- `Instant.now()` đọc đồng hồ hệ thống, khiến test phụ thuộc thời điểm thực thi.

Test vẫn có thể chạy, nhưng khó thiết lập dữ liệu và kết quả cố định. Nếu singleton giữ cache hoặc trạng thái có thể thay đổi, test còn có thể ảnh hưởng lẫn nhau. Khi đó lỗi có thể chỉ xuất hiện khi chạy cả bộ test hoặc chạy song song.

**Nguyên tắc thiết kế:** một đơn vị nghiệp vụ nên nhận được các cộng tác viên có ảnh hưởng đến hành vi của nó. Test có thể cung cấp bản thay thế phù hợp; ứng dụng thật cung cấp adapter hoặc triển khai thật.

## 2. Phân biệt static, singleton và trạng thái toàn cục

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

| Khái niệm | Dấu hiệu | Rủi ro đối với unit test |
| --- | --- | --- |
| **Static method** | Gọi trực tiếp `SomeType.doWork()` mà không cần đối tượng. | Nếu phương thức đọc thời gian, file, mạng hoặc cấu hình, test không có điểm thay thế phụ thuộc. |
| **Singleton** | Một điểm truy cập cung cấp một instance dùng chung, thường qua `getInstance()`. | Trạng thái có thể tồn tại qua nhiều test; khó kiểm soát vòng đời và dữ liệu giữa các test. |
| **Global state** | Dữ liệu có thể đọc/ghi từ nhiều nơi, ví dụ static field, registry, system property hoặc biến môi trường. | Test phụ thuộc thứ tự, cần khôi phục trạng thái và dễ xung đột khi chạy song song. |

Không phải mọi static method đều có hại. Hàm tiện ích **thuần** nhận đầu vào và chỉ trả kết quả, không đọc/ghi trạng thái bên ngoài, thường dễ kiểm thử:

```java
BigDecimal total = TaxCalculator.addTax(netAmount, taxRate);
```

Nếu `addTax` luôn cho cùng kết quả với cùng đầu vào và không có tác dụng phụ, không cần biến nó thành interface chỉ để mock. Vấn đề xuất hiện khi một lời gọi `static` che giấu I/O, đồng hồ, sinh số ngẫu nhiên, cấu hình hoặc trạng thái thay đổi.

Tương tự, một singleton bất biến, an toàn luồng và chỉ chứa dữ liệu cố định có thể không gây vấn đề thực tế. Rủi ro cao nhất nằm ở singleton có trạng thái thay đổi, tài nguyên ngoài tiến trình, cache có thể quan sát hoặc một service locator mà bất kỳ lớp nào cũng có thể truy cập.

## 3. Chuyển phụ thuộc ẩn thành phụ thuộc tường minh

Có thể áp dụng một quy trình nhỏ:

1. **Tìm điểm không xác định:** thời gian, số ngẫu nhiên, ID, môi trường, file, mạng, cơ sở dữ liệu hoặc trạng thái dùng chung.
2. **Đặt tên cho khả năng cần dùng:** ví dụ `ExchangeRateProvider`, `IdGenerator`, `Clock` hoặc `Configuration`.
3. **Đưa khả năng đó vào constructor:** SUT không tự tra cứu implementation.
4. **Cung cấp implementation ở ranh giới ứng dụng:** composition root tạo đối tượng thật và nối các phụ thuộc.
5. **Trong unit test, cung cấp fake hoặc mock:** điều khiển phản hồi, thời gian và dữ liệu để kết quả có thể lặp lại.

Sơ đồ luồng phụ thuộc sau khi refactor:

```mermaid
flowchart TD
    A[Composition root] -->|cung cấp implementation thật| B[QuoteService]
    C[Unit test] -->|cung cấp mock / fake / Clock.fixed| B
    B --> D[ExchangeRateProvider]
    B --> E[IdGenerator]
    B --> F[java.time.Clock]
    D --> G[Adapter gọi dịch vụ tỷ giá]
    E --> H[Adapter sinh ID]
```

`QuoteService` chỉ phụ thuộc vào các hợp đồng mà nó cần. Ứng dụng quyết định dùng adapter thật; unit test quyết định dùng mock, fake hoặc implementation cố định.

## 4. Refactor ví dụ: inject dịch vụ, ID và đồng hồ

Trước hết, mô tả các khả năng bằng interface nhỏ. `Clock` đã có sẵn trong Java nên không cần tự tạo abstraction cho thời gian.

```java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;

interface ExchangeRateProvider {
    BigDecimal rateFor(String currency);
}

interface IdGenerator {
    String nextId();
}

final class Quote {
    private final String id;
    private final Instant createdAt;
    private final BigDecimal total;

    Quote(String id, Instant createdAt, BigDecimal total) {
        this.id = id;
        this.createdAt = createdAt;
        this.total = total;
    }

    String getId() { return id; }
    Instant getCreatedAt() { return createdAt; }
    BigDecimal getTotal() { return total; }
}

final class QuoteService {
    private final ExchangeRateProvider rates;
    private final IdGenerator ids;
    private final Clock clock;

    QuoteService(ExchangeRateProvider rates, IdGenerator ids, Clock clock) {
        this.rates = rates;
        this.ids = ids;
        this.clock = clock;
    }

    Quote create(String currency, BigDecimal amount) {
        BigDecimal rate = rates.rateFor(currency);
        String id = ids.nextId();
        Instant createdAt = Instant.now(clock);
        return new Quote(id, createdAt, amount.multiply(rate));
    }
}
```

Constructor thể hiện rõ ba cộng tác viên mà dịch vụ cần. Không có lời gọi singleton, không tự sinh ID và không đọc đồng hồ hệ thống bên trong logic nghiệp vụ. Nhờ vậy, test có thể quyết định cả ba giá trị.

### Unit test với Mockito và `Clock.fixed`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class QuoteServiceTest {
    @Test
    void tao_bao_gia_voi_ty_gia_id_va_thoi_gian_co_dinh() {
        ExchangeRateProvider rates = mock(ExchangeRateProvider.class);
        IdGenerator ids = mock(IdGenerator.class);

        when(rates.rateFor("USD"))
                .thenReturn(new BigDecimal("1.25"));
        when(ids.nextId()).thenReturn("quote-001");

        Instant fixedInstant = Instant.parse("2026-01-15T10:00:00Z");
        Clock fixedClock = Clock.fixed(fixedInstant, ZoneOffset.UTC);
        QuoteService sut = new QuoteService(rates, ids, fixedClock);

        Quote quote = sut.create("USD", new BigDecimal("100.00"));

        assertEquals("quote-001", quote.getId());
        assertEquals(fixedInstant, quote.getCreatedAt());
        assertEquals(new BigDecimal("125.0000"), quote.getTotal());
    }
}
```

Test không cần mock `Clock`: `Clock.fixed` là một implementation Java có hành vi xác định, thích hợp để kiểm soát thời gian. Mockito chỉ thay thế hai cộng tác viên mà test muốn quy định phản hồi. Phép kiểm tra kết quả cho biết dịch vụ đã dùng đúng ID, thời gian và tỷ giá. Nếu có thêm hiệu ứng bên ngoài như gửi sự kiện, có thể verify riêng hiệu ứng ấy.

Lưu ý: phép nhân `BigDecimal` giữ scale theo toán hạng. Với `100.00 × 1.25`, kết quả có scale là 4 (`125.0000`), vì vậy assertion trong ví dụ dùng đúng scale. Nếu nghiệp vụ cần quy tắc làm tròn tiền tệ, hãy áp dụng `setScale` với `RoundingMode` được quy định rõ và kiểm thử quy tắc đó.

## 5. Xử lý singleton: quản lý vòng đời ở composition root

Singleton thường xuất hiện dưới dạng:

```java
final class LegacyRateService {
    private static final LegacyRateService INSTANCE = new LegacyRateService();

    private LegacyRateService() { }

    static LegacyRateService getInstance() {
        return INSTANCE;
    }

    BigDecimal rateFor(String currency) {
        // Đọc cache hoặc gọi hệ thống bên ngoài.
        throw new UnsupportedOperationException("implementation omitted");
    }
}
```

Lớp nghiệp vụ gọi `LegacyRateService.getInstance()` sẽ bị gắn chặt với cách tạo và vòng đời của service đó. Test khó thay thế instance, đặc biệt nếu constructor bị ẩn và singleton giữ trạng thái.

Một hướng chuyển đổi là tạo adapter thực hiện interface, rồi inject adapter vào SUT:

```java
final class LegacyRateAdapter implements ExchangeRateProvider {
    private final LegacyRateService legacy;

    LegacyRateAdapter(LegacyRateService legacy) {
        this.legacy = legacy;
    }

    @Override
    public BigDecimal rateFor(String currency) {
        return legacy.rateFor(currency);
    }
}
```

Ở composition root, ứng dụng tạo một adapter dùng chung và truyền nó cho các dịch vụ cần tỷ giá. Nếu legacy API chỉ cho phép truy cập qua `getInstance()`, việc gọi singleton có thể được giữ trong adapter trong giai đoạn chuyển tiếp. `QuoteService` vẫn nhận `ExchangeRateProvider`, vì thế unit test có thể mock interface mà không chạm vào singleton thật.

Ví dụ ở điểm khởi tạo ứng dụng:

```java
ExchangeRateProvider rates = new LegacyRateAdapter(
        LegacyRateService.getInstance());
IdGenerator ids = new UuidGenerator();
Clock clock = Clock.systemUTC();

QuoteService quoteService = new QuoteService(rates, ids, clock);
```

Các lớp `UuidGenerator` và adapter là implementation do ứng dụng cung cấp. Lời gọi singleton chỉ còn ở điểm lắp ghép, nơi vòng đời và cấu hình được quyết định.

Về lâu dài, nếu có thể sửa legacy class, hãy chuyển nó thành một implementation thông thường với constructor phù hợp. Composition root hoặc container dependency injection có thể quản lý một instance dùng chung. **Dùng chung một instance là quyết định về vòng đời ở cấp ứng dụng; nó không đòi hỏi mọi lớp phải tự gọi một global accessor.**

Không nên thêm `setInstanceForTest(...)`, `resetSingleton()` hoặc setter public chỉ để unit test thay trạng thái. Những hook đó mở rộng API toàn cục và có thể gây race condition khi test chạy song song. Nếu cần reset trạng thái để kiểm tra adapter hoặc tích hợp, hãy giới hạn vòng đời đối tượng ở fixture/test container, hoặc cung cấp một instance độc lập qua constructor.

## 6. Xử lý static method và API môi trường

Với một lời gọi static, hãy xác định nó thuộc trường hợp nào:

| Trường hợp | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Hàm thuần, xác định | `Money.round(amount, scale)` | Giữ static; kiểm thử trực tiếp bằng input/output. |
| Lấy thời gian | `Instant.now()` | Inject `Clock`; dùng `Clock.fixed` trong test. |
| Sinh định danh/ngẫu nhiên | `UUID.randomUUID()` | Inject `IdGenerator` nếu nghiệp vụ cần kiểm soát hoặc khẳng định ID. |
| Đọc cấu hình/môi trường | `System.getenv`, `System.getProperty` | Đọc ở composition root, chuyển thành object cấu hình bất biến hoặc interface provider. |
| Truy cập file hoặc mạng | `Files.*`, client static toàn cục | Đặt sau adapter/interface; dùng thư mục tạm hoặc fake server trong test phù hợp. |
| Static mutable state | `static Map`, registry có setter | Chuyển thành instance có vòng đời rõ ràng và inject vào nơi sử dụng. |

Ví dụ, thay vì để mọi lớp đọc trực tiếp system property:

```java
final class AppConfig {
    private final URI paymentEndpoint;

    AppConfig(URI paymentEndpoint) {
        this.paymentEndpoint = paymentEndpoint;
    }

    URI paymentEndpoint() {
        return paymentEndpoint;
    }
}

// Composition root đọc cấu hình đúng một lần rồi truyền AppConfig
// vào các thành phần cần dùng.
```

Test có thể tạo `new AppConfig(URI.create("https://example.test/payments"))` mà không sửa system property của tiến trình. Object cấu hình nên bất biến để một test không thể âm thầm thay đổi cấu hình mà test khác đang dùng.

### Có nên dùng static mocking?

Mockito hỗ trợ mock một số static method thông qua `MockedStatic` ở phiên bản và cấu hình phù hợp. Đây có thể là giải pháp chuyển tiếp để kiểm tra code legacy khi chưa thể refactor ngay. Tuy nhiên, static mock có phạm vi mở/đóng và cần được đóng đúng cách; nó cũng làm test phụ thuộc vào cách triển khai gọi static API.

```java
try (MockedStatic<LegacyIds> mocked = mockStatic(LegacyIds.class)) {
    mocked.when(LegacyIds::next).thenReturn("id-test");

    // Gọi code legacy và assertion tại đây.
}
```

Đoạn minh họa yêu cầu `import org.mockito.MockedStatic;` và `import static org.mockito.Mockito.mockStatic;`, đồng thời project phải dùng phiên bản Mockito hỗ trợ static mocking. Phạm vi `try` giúp đóng mock sau test. Hãy xem đây là một seam tạm thời cho legacy code; nếu static method đại diện cho một phụ thuộc thay đổi được, interface/adapter được inject thường làm ranh giới rõ hơn và test ít gắn với chi tiết nội bộ hơn.

## 7. Trạng thái toàn cục và test chạy độc lập

Trạng thái toàn cục có thể xuất hiện ngoài singleton:

- `static` collection được nhiều service cùng sửa.
- `System.setProperty(...)` hoặc biến môi trường được đọc trực tiếp.
- Registry chứa handler/plugin được đăng ký trong quá trình khởi tạo.
- Cache dùng chung và không có cách xác định vòng đời.
- Default locale, timezone hoặc thư mục làm việc của tiến trình.

Các thay đổi này có thể khiến test pass riêng lẻ nhưng fail khi chạy cả suite. Ví dụ, test A đổi `user.timezone`, test B giả định timezone mặc định; kết quả của B phụ thuộc vào việc A chạy trước hay sau. Với static collection, test có thể để lại phần tử và làm test kế tiếp nhìn thấy dữ liệu cũ.

Các cách giảm rủi ro:

1. Ưu tiên dữ liệu cục bộ trong từng test và đối tượng có vòng đời ngắn.
2. Đưa cấu hình vào object bất biến được tạo cho từng ứng dụng hoặc fixture.
3. Dùng `@TempDir` của JUnit 5 cho file tạm thay vì chia sẻ một thư mục cố định.
4. Nếu bắt buộc thay system property hoặc default locale/timezone trong test, lưu giá trị cũ và khôi phục trong `finally` hoặc callback teardown, kể cả khi assertion thất bại.
5. Không dựa vào thứ tự test; chạy song song chỉ khi các test không ghi cùng trạng thái dùng chung.

Ví dụ khôi phục system property khi chưa thể loại bỏ legacy access:

```java
String previous = System.getProperty("app.mode");
try {
    System.setProperty("app.mode", "test");
    // Thực hiện test legacy.
} finally {
    if (previous == null) {
        System.clearProperty("app.mode");
    } else {
        System.setProperty("app.mode", previous);
    }
}
```

Đây là biện pháp cô lập cho test chuyển tiếp. Nếu nhiều test cùng sửa một property, chúng vẫn có thể tranh chấp khi chạy song song; cần tuần tự hóa các test đó hoặc loại bỏ trạng thái tiến trình khỏi đường đi của logic nghiệp vụ.

## 8. Chọn mức abstraction vừa đủ

Không nên biến mọi hàm thành interface chỉ vì có thể mock. Mục tiêu là làm rõ **ranh giới thay đổi hoặc có tác dụng phụ**:

- Giữ phép tính thuần trong code thật và kiểm tra bằng assertion.
- Inject phụ thuộc bên ngoài như database, HTTP client, filesystem, clock hoặc nguồn ID khi cần điều khiển chúng trong test.
- Dùng fake khi một triển khai nhỏ có trạng thái giúp test rõ ràng hơn nhiều mock call.
- Dùng Mockito mock khi cần stub phản hồi hoặc verify một tương tác qua ranh giới.
- Để SUT là đối tượng thật; tránh mock chính lớp đang muốn kiểm tra.

Nếu interface chỉ có một implementation, điều đó không tự động có nghĩa abstraction là thừa. Nó có thể mô tả ranh giới với hệ thống ngoài. Ngược lại, interface cho một phép cộng thuần túy không tạo thêm giá trị nếu không có lý do thiết kế khác.

## 9. Lộ trình refactor code legacy

Khi code đã có nhiều lời gọi static hoặc singleton, có thể thay đổi theo từng bước nhỏ:

1. Chọn một lớp nghiệp vụ đang khó test và liệt kê các lời gọi ẩn có ảnh hưởng đến kết quả.
2. Tạo interface/adapter quanh một phụ thuộc tại một thời điểm; giữ nguyên hành vi adapter khi gọi hệ thống thật.
3. Thêm constructor nhận phụ thuộc và chuyển logic nghiệp vụ sang dùng field được inject.
4. Cập nhật composition root để nối adapter thật; giữ facade cũ nếu còn caller legacy cần tương thích.
5. Viết unit test với fake/mock/`Clock.fixed`, sau đó thêm test cho adapter ở ranh giới tích hợp nếu cần.
6. Khi không còn caller, xóa đường truy cập global cũ và các hook reset không cần thiết.

Refactor từng phụ thuộc giúp phạm vi thay đổi dễ review. Có thể giữ một adapter mỏng quanh static API trong một thời gian; điều quan trọng là logic nghiệp vụ mới không tiếp tục lan truyền phụ thuộc ẩn.

## 10. Tự kiểm tra

1. `TaxCalculator.addTax(amount, rate)` là hàm thuần, không đọc trạng thái. Có cần mock nó không? **Không.** Kiểm tra trực tiếp kết quả với các đầu vào đại diện.
2. Một dịch vụ gọi `Instant.now()` và test cần ngày giờ cố định. Nên làm gì? **Inject `Clock`** và dùng `Clock.fixed(...)` trong test.
3. Vì sao một singleton có mutable cache dễ làm test phụ thuộc thứ tự? **Vì dữ liệu tồn tại qua nhiều test và một test có thể thay đổi trạng thái mà test khác đọc được.**
4. Ứng dụng vẫn muốn dùng một `ExchangeRateProvider` duy nhất. Có cần singleton accessor trong mọi lớp không? **Không.** Composition root có thể tạo một instance và inject cùng instance đó vào các consumer.
5. Khi chưa thể sửa static API legacy, static mocking có thể dùng không? **Có thể**, nếu Mockito và cấu hình hỗ trợ; giới hạn phạm vi, đóng mock đúng cách và coi đây là giải pháp chuyển tiếp.

**Ghi nhớ:** phụ thuộc ẩn khiến test khó điều khiển vì SUT tự tìm tài nguyên hoặc đọc trạng thái ngoài phạm vi của nó. Hãy giữ hàm thuần đơn giản, đưa I/O và trạng thái có thể thay đổi qua interface hoặc object cấu hình, rồi nối implementation thật ở composition root. Unit test có thể cung cấp mock, fake và đồng hồ cố định để kiểm tra hành vi mà không cần dựa vào singleton, thời gian thực hay trạng thái toàn cục.
