# @MethodSource và tách dữ liệu kiểm thử khỏi việc tạo mock

Trong chương **Kết hợp JUnit** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành sử dụng **test double** và **Mockito** để cô lập phụ thuộc trong unit test Java: tạo stub, dùng argument matcher, `verify` và `ArgumentCaptor`. Khi có nhiều bộ dữ liệu cần áp dụng cho **cùng một hành vi**, JUnit Jupiter cung cấp `@ParameterizedTest` kết hợp `@MethodSource` để tránh viết nhiều test gần như giống nhau.

Một quyết định thiết kế quan trọng là **không trộn nguồn dữ liệu tham số với việc tạo mock và cấu hình stubbing**. Nguồn `@MethodSource` nên mô tả các tình huống đầu vào và kết quả kỳ vọng; test method mới tạo hoặc nhận các mock cho từng lượt thực thi, cấu hình collaborator, chạy SUT thật và viết assertion. Cách này giúp ca kiểm thử độc lập, ít phụ thuộc trạng thái dùng chung và ít bị vỡ khi refactor.

> **Quy tắc chủ đạo:** `@MethodSource` cung cấp **dữ liệu của kịch bản**; `MockitoExtension` quản lý **mock của lượt test**; còn `@ParameterizedTest` chạy **Arrange–Act–Assert** với SUT thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Dùng `@ParameterizedTest` và `@MethodSource` với một factory trả `Stream<Arguments>` để kiểm tra nhiều ca JUnit 5.
2. Phân biệt dữ liệu đầu vào/kỳ vọng với phụ thuộc Mockito như `@Mock`, `when` và `verify`.
3. Đặt stubbing **bên trong test method** để mỗi bộ dữ liệu chỉ cấu hình những collaborator thực sự cần.
4. Hiểu vòng đời `@BeforeEach`, `MockitoExtension` và mock khi một parameterized test được gọi nhiều lần.
5. Tránh nguồn dữ liệu có side effect, stream chứa mock tái sử dụng, mutable object dùng chung, `UnnecessaryStubbingException` và assertion lấy công thức kỳ vọng từ cùng logic SUT.
6. Biết khi nào `@MethodSource` hợp lý hơn `@ValueSource`/`@CsvSource` và khi nào nên tách test thay vì tạo một bảng tham số khổng lồ.

## 2. Vì sao cần tách dữ liệu khỏi mock?

Giả sử dịch vụ tính báo giá vận chuyển cần kiểm thử ba vùng hoặc ba ngưỡng khối lượng. Có hai loại thứ cần chuẩn bị:

- **Dữ liệu kịch bản:** mã đơn, vùng vận chuyển, khối lượng, mức phí cơ bản mà cổng ngoài trả, tổng phí kỳ vọng và mô tả ca test.
- **Môi trường kiểm thử:** SUT thật, mock `RateGateway`, mock `QuotePublisher`, và những quy tắc stubbing/verification của từng ca.

Nếu factory của `@MethodSource` vừa tạo dữ liệu vừa gọi `mock(...)` và `when(...)`, dữ liệu sẽ bị gắn vào một đối tượng sống có lịch sử tương tác, stubbing, trạng thái nghiêm ngặt và vòng đời khó kiểm soát. Nguồn dữ liệu còn có thể được JUnit lấy ở thời điểm khác với quá trình khởi tạo fixture của từng lượt test.

Tách hai trách nhiệm làm luồng thực thi dễ hiểu:

```mermaid
flowchart TD
    D["static @MethodSource factory<br/>Tạo các dòng dữ liệu thuần"] --> P["JUnit @ParameterizedTest<br/>Một lượt cho mỗi dòng"]
    P --> M["MockitoExtension + @BeforeEach<br/>Mock và SUT riêng cho lượt hiện tại"]
    M --> A["Arrange<br/>Stub collaborator theo dòng dữ liệu"]
    A --> X["Act<br/>Chạy logic SUT thật"]
    X --> V["Assert / verify<br/>Kết quả và tương tác nghiệp vụ"]
```

**SUT** là đối tượng thật đang được kiểm thử; **collaborator** là phụ thuộc SUT gọi tới. Mockito mock có thể làm **stub** khi trả phí và làm **mock/test spy** khi test kiểm chứng lời gọi. `@MethodSource` không tự là test double: nó chỉ là cách JUnit đưa dữ liệu vào test.

## 3. Cú pháp cốt lõi của @MethodSource

Một mẫu ngắn:

```java
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class BasicMethodSourceTest {
    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("additionCases")
    void addsTwoNumbers(String scenario, int left, int right, int expected) {
        assertEquals(expected, Math.addExact(left, right));
    }

    static Stream<Arguments> additionCases() {
        return Stream.of(
                Arguments.of("positive values", 2, 3, 5),
                Arguments.of("negative value", -2, 3, 1),
                Arguments.of("zero boundary", 0, 0, 0)
        );
    }
}
```

Đoạn này minh họa riêng JUnit, chưa cần Mockito. Mỗi `Arguments.of(...)` là một tập giá trị cho các tham số test, **đúng số lượng và thứ tự**. JUnit gọi test nhiều lần, mỗi lần lấy một dòng dữ liệu.

| Thành phần | Vai trò | Lưu ý |
| --- | --- | --- |
| `@ParameterizedTest` | Đánh dấu test chạy theo nhiều bộ tham số. | Dùng API từ `junit-jupiter-params`. |
| `@MethodSource("additionCases")` | Chỉ định factory cung cấp argument. | Nếu bỏ tên, JUnit tìm factory theo tên test method. |
| `static Stream<Arguments> additionCases()` | Trả các bộ dữ liệu cho JUnit. | Thông thường phải `static` với vòng đời test instance mặc định. |
| `Arguments.of(...)` | Gói các giá trị của một lần chạy. | Thứ tự phải trùng chữ ký phương thức test. |
| `name = "[{index}] {0}"` | Hiển thị chỉ số và tên kịch bản trong báo cáo. | `{0}` là đối số đầu tiên, không phải tên tham số Java. |

Với nguồn dữ liệu ở lớp khác, `@MethodSource` còn hỗ trợ tên factory đủ định danh như `"com.example.testing.QuoteCases#validQuotes"`; factory bên ngoài cần là phương thức `static` phù hợp. Không nên chọn nguồn bên ngoài chỉ để chia sẻ mock giữa các lớp test: chia sẻ **dữ liệu thuần** thì được, chia sẻ **Mockito fixture sống** thì khó cô lập.

### Dùng đúng phần phụ thuộc JUnit

Trong thực hành cần **JUnit Jupiter API**, **JUnit Jupiter Params** và engine tương ứng; dùng Mockito thì cần thêm `mockito-core` và `mockito-junit-jupiter` (cùng phiên bản tương thích). Việc chỉ có `junit-jupiter-api` mà thiếu module `junit-jupiter-params` có thể khiến `@ParameterizedTest` hoặc `@MethodSource` không được biên dịch.

## 4. SUT Java 17: báo giá vận chuyển qua gateway bên ngoài

Ta dùng một ví dụ xuyên suốt để thấy rõ chỗ cần mock và chỗ cần dữ liệu. `ShippingQuoteService` nhận đơn, vùng, khối lượng; hỏi phí cơ bản từ một gateway và cộng **2.500 VND phí xử lý**. Nếu đầu vào không hợp lệ hoặc gateway trả phí âm, service **không được phát báo giá**.

Các kiểu có thể đặt trong những file Java riêng cùng package:

```java
interface RateGateway {
    long baseFeeVnd(String zone, int weightKg);
}

interface QuotePublisher {
    void publish(ShippingQuote quote);
}

record ShippingQuote(
        String orderId,
        String zone,
        int weightKg,
        long totalFeeVnd) {}

final class ShippingQuoteService {
    private static final long HANDLING_FEE_VND = 2_500L;

    private final RateGateway rates;
    private final QuotePublisher publisher;

    ShippingQuoteService(RateGateway rates, QuotePublisher publisher) {
        this.rates = rates;
        this.publisher = publisher;
    }

    ShippingQuote quote(String orderId, String zone, int weightKg) {
        if (orderId == null || orderId.isBlank()
                || zone == null || zone.isBlank()
                || weightKg <= 0) {
            throw new IllegalArgumentException("Invalid shipment");
        }

        long baseFee = rates.baseFeeVnd(zone, weightKg);
        if (baseFee < 0) {
            throw new IllegalStateException("Rate unavailable");
        }

        long totalFee = Math.addExact(baseFee, HANDLING_FEE_VND);
        ShippingQuote quote = new ShippingQuote(
                orderId, zone, weightKg, totalFee);
        publisher.publish(quote);
        return quote;
    }
}
```

**Vai trò của các đối tượng:**

- `ShippingQuoteService` là **SUT thật**; phần cộng phí và việc chặn xuất bản sau lỗi vẫn phải chạy thật.
- `RateGateway` là **collaborator được stub**: từng ca test quyết định cổng ngoài trả phí gì.
- `QuotePublisher` là **collaborator được verify**: test kiểm tra báo giá có được gửi hay bị chặn.
- `ShippingQuote` là **record thật**: dùng `equals` theo giá trị; không cần mock hay spy record.
- Các con số và chuỗi trong `Arguments.of(...)` là **dữ liệu kiểm thử**, không phải mock.

## 5. Một lớp @ParameterizedTest hoàn chỉnh với MockitoExtension

Ví dụ sau kết hợp JUnit 5 và Mockito. Đặt `ShippingQuoteServiceTest.java` trong cùng package với mã sản xuất:

```java
import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;

    private ShippingQuoteService sut;

    @BeforeEach
    void setUp() {
        // Khởi tạo SUT thật cho lượt thực thi hiện tại.
        sut = new ShippingQuoteService(rates, publisher);
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("validQuoteCases")
    void quotesUseTheRateForEachCase(
            String scenario,
            String orderId,
            String zone,
            int weightKg,
            long baseFeeVnd,
            long expectedTotalVnd) {

        // Arrange: stub riêng cho đúng bộ dữ liệu của lần chạy này.
        when(rates.baseFeeVnd(zone, weightKg))
                .thenReturn(baseFeeVnd);

        // Act: chạy logic thật.
        ShippingQuote actual = sut.quote(orderId, zone, weightKg);

        // Assert: tổng kỳ vọng là dữ liệu kiểm thử đã xác định trước.
        ShippingQuote expected = new ShippingQuote(
                orderId, zone, weightKg, expectedTotalVnd);
        assertEquals(expected, actual);

        // Verify những tương tác có ý nghĩa nghiệp vụ.
        verify(rates).baseFeeVnd(zone, weightKg);
        verify(publisher).publish(expected);
    }

    static Stream<Arguments> validQuoteCases() {
        // Chỉ dữ liệu: tuyệt đối không tạo mock hoặc gọi when(...).
        return Stream.of(
                Arguments.of(
                        "city, one kg",
                        "ORD-1", "CITY", 1, 9_000L, 11_500L),
                Arguments.of(
                        "remote, three kg",
                        "ORD-2", "REMOTE", 3, 27_000L, 29_500L),
                Arguments.of(
                        "zero base fee is allowed",
                        "ORD-3", "CITY", 2, 0L, 2_500L)
        );
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("invalidRequestCases")
    void rejectsInvalidRequestsWithoutUsingCollaborators(
            String scenario,
            String orderId,
            String zone,
            int weightKg) {

        // Không stub gateway: validation phải xảy ra trước mọi I/O.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.quote(orderId, zone, weightKg));
        assertEquals("Invalid shipment", error.getMessage());
        verifyNoInteractions(rates, publisher);
    }

    static Stream<Arguments> invalidRequestCases() {
        return Stream.of(
                Arguments.of("null order", null, "CITY", 1),
                Arguments.of("blank order", " ", "CITY", 1),
                Arguments.of("null zone", "ORD-4", null, 1),
                Arguments.of("blank zone", "ORD-4", "  ", 1),
                Arguments.of("zero weight", "ORD-4", "CITY", 0),
                Arguments.of("negative weight", "ORD-4", "CITY", -1)
        );
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("unavailableRateCases")
    void negativeGatewayRateMustNotBePublished(
            String scenario,
            String zone,
            int weightKg,
            long baseFeeVnd) {

        // Arrange: ở nhánh này gateway ĐƯỢC gọi.
        when(rates.baseFeeVnd(zone, weightKg))
                .thenReturn(baseFeeVnd);

        // Act + Assert
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quote("ORD-5", zone, weightKg));
        assertEquals("Rate unavailable", error.getMessage());

        // Gateway đã được hỏi, nhưng không được phát báo giá lỗi.
        verify(rates).baseFeeVnd(zone, weightKg);
        verifyNoInteractions(publisher);
    }

    static Stream<Arguments> unavailableRateCases() {
        return Stream.of(
                Arguments.of("negative base fee", "CITY", 1, -1L),
                Arguments.of("remote rate unavailable", "REMOTE", 3, -50L)
        );
    }
}
```

**Ba nhóm test có ba hợp đồng riêng:**

1. **Thành công:** với phí cơ bản đã biết, SUT phải cộng 2.500 VND, trả đúng `ShippingQuote` và phát đúng dữ liệu qua publisher.
2. **Đầu vào không hợp lệ:** SUT phải ném `IllegalArgumentException` **trước khi gọi** cả rate gateway lẫn publisher. Nhóm này không cần stub.
3. **Gateway trả phí âm:** gateway đã được gọi và được stub trả giá trị âm; SUT phải ném `IllegalStateException` và **không phát báo giá**.

**Lưu ý về `scenario`:** tham số đầu tiên được đưa vào để hiển thị tên ca kiểm thử bằng `{0}`. Nó là nhãn tài liệu, không phải đối số của SUT. Các giá trị `expectedTotalVnd` được khai báo tường minh, không tính bằng cách gọi lại thuật toán cần kiểm tra.

## 6. Vì sao mock được tạo cho mỗi lượt tham số?

Với cấu hình JUnit Jupiter thông thường, vòng đời test instance mặc định là **`PER_METHOD`**. Một parameterized test có ba dòng dữ liệu được chạy thành ba lần gọi test riêng. Trong mỗi lần gọi:

1. JUnit nhận một bộ dữ liệu từ `@MethodSource`.
2. JUnit/`MockitoExtension` chuẩn bị môi trường của lượt test: trường `@Mock` được khởi tạo và callback `@BeforeEach` chạy.
3. Test method nhận đúng dòng dữ liệu hiện tại, cấu hình `when(...)` trên mock của lượt đó.
4. SUT thực thi; `assertEquals`, `assertThrows` và `verify` kiểm tra kết quả.
5. Sau lượt kiểm thử, extension thực hiện các bước quản lý lifecycle và kiểm tra stubbing tương ứng.

Không nên phụ thuộc vào **thời điểm chính xác JUnit gọi hoặc tiêu thụ stream nguồn** để xây dựng tài nguyên Mockito. Những gì test phải dựa vào là mỗi lượt kiểm thử có fixture được chuẩn bị hợp lệ **trước khi test method chạy** và việc thiết lập mock nằm trong chính lượt đó.

| Dòng dữ liệu | `@Mock rates` | `@Mock publisher` | Cấu hình |
| --- | --- | --- | --- |
| `CITY`, 1 kg | Mock cho lượt test A | Mock cho lượt A | Stub trả `9_000L`. |
| `REMOTE`, 3 kg | Mock cho lượt test B | Mock cho lượt B | Stub trả `27_000L`. |
| `CITY`, 2 kg | Mock cho lượt test C | Mock cho lượt C | Stub trả `0L`. |

Các mock **không cần chung instance** và không nên mang lịch sử `verify` của dòng A sang B. Đây là điểm khác với việc tạo một mock trong factory rồi truyền chung object ấy cho nhiều dòng.

### @BeforeEach nên làm gì?

`@BeforeEach` phù hợp để tạo SUT và các đối tượng thật nhỏ:

```java
@BeforeEach
void setUp() {
    sut = new ShippingQuoteService(rates, publisher);
}
```

**Không nên** đặt mọi stub dùng cho mọi kịch bản vào `@BeforeEach`:

```java
// Phản ví dụ: các test invalid request sẽ không gọi gateway.
@BeforeEach
void setUp() {
    sut = new ShippingQuoteService(rates, publisher);
    when(rates.baseFeeVnd("CITY", 1)).thenReturn(9_000L);
    when(rates.baseFeeVnd("REMOTE", 3)).thenReturn(27_000L);
}
```

Với cơ chế strict stubbing, nhiều lượt test sẽ không sử dụng một hoặc cả hai stub, dẫn tới cảnh báo hoặc `UnnecessaryStubbingException`. Hãy stub **gần bước Act** trong từng phương thức test, đúng với trường hợp được chọn.

## 7. Không tạo mock bên trong factory @MethodSource

Cách viết nên tránh:

```java
// PHẢN VÍ DỤ — đừng lấy mock sống làm dữ liệu kiểm thử.
static Stream<Arguments> problematicCases() {
    RateGateway rates = mock(RateGateway.class);
    when(rates.baseFeeVnd("CITY", 1)).thenReturn(9_000L);

    return Stream.of(
            Arguments.of("CITY", 1, rates),
            Arguments.of("REMOTE", 3, rates)
    );
}
```

Vì sao thiết kế này gây rủi ro?

- **Chia sẻ mock:** hai dòng giữ cùng object `rates`, gồm cả stubbing và invocation history. Nếu JUnit thực thi nhiều lượt khác nhau hoặc song song, trạng thái dễ bị trộn.
- **Mất phân tách:** một lớp lẽ ra chỉ cung cấp dữ liệu lại phải biết cách Mockito cấu hình collaborator.
- **Khó sử dụng strict stubbing:** factory không tương ứng rõ ràng với một phiên Mockito của từng lượt test.
- **Dễ che thiếu dữ liệu:** stub `CITY` có thể được dùng ngoài ý định, còn ca `REMOTE` lại nhận phản hồi mặc định thay vì một phí hợp lệ.
- **Khó tái sử dụng:** không thể dùng bộ dữ liệu ấy với một fake in-memory hoặc test tích hợp không dùng Mockito.

Cách tốt:

```java
// Nguồn chỉ có giá trị thuần.
static Stream<Arguments> rateCases() {
    return Stream.of(
            Arguments.of("CITY", 1, 9_000L),
            Arguments.of("REMOTE", 3, 27_000L)
    );
}

// Bên trong @ParameterizedTest:
void quoteHasExpectedFee(String zone, int weightKg, long baseFee) {
    when(rates.baseFeeVnd(zone, weightKg)).thenReturn(baseFee);
    // Chạy SUT và assert theo hợp đồng...
}
```

Phương thức `quoteHasExpectedFee` ở ví dụ cuối là **trích đoạn minh họa**, không phải một test JUnit độc lập; muốn chạy cần annotation `@ParameterizedTest`, `@MethodSource("rateCases")` và các fixture trong lớp đầy đủ. Điểm chính: factory cung cấp **giá trị**, không tạo test double.

### Không lấy trường @Mock của test từ source static

Đừng viết factory static đọc `rates` là trường `@Mock` trong test class. Trường instance không thể được truy cập trực tiếp từ một phương thức `static`, và quan trọng hơn, factory không phải giai đoạn chuẩn để stub mock của một lượt test cụ thể. Thêm `@TestInstance(PER_CLASS)` chỉ để factory truy cập field mock là giải pháp sai mục đích.

## 8. @MethodSource có thể trả record dữ liệu để giảm nhầm thứ tự

Với nhiều cột có cùng kiểu (`long baseFee` và `long expectedTotal`), các lời gọi `Arguments.of(...)` có thể khó đọc hoặc đảo nhầm thứ tự. Có thể tạo một **record mô tả ca test**, hoàn toàn không liên quan Mockito:

```java
record QuoteCase(
        String scenario,
        String orderId,
        String zone,
        int weightKg,
        long baseFeeVnd,
        long expectedTotalVnd) {}
```

Factory có thể trả một record cho mỗi lượt:

```java
static Stream<QuoteCase> quoteCaseObjects() {
    return Stream.of(
            new QuoteCase(
                    "city one kg", "ORD-1", "CITY", 1,
                    9_000L, 11_500L),
            new QuoteCase(
                    "remote three kg", "ORD-2", "REMOTE", 3,
                    27_000L, 29_500L)
    );
}
```

Một parameterized test khác có thể nhận đúng một `QuoteCase`:

```java
@ParameterizedTest
@MethodSource("quoteCaseObjects")
void quoteFromRecordCase(QuoteCase data) {
    when(rates.baseFeeVnd(data.zone(), data.weightKg()))
            .thenReturn(data.baseFeeVnd());

    ShippingQuote actual = sut.quote(
            data.orderId(), data.zone(), data.weightKg());

    assertEquals(new ShippingQuote(
            data.orderId(), data.zone(),
            data.weightKg(), data.expectedTotalVnd()), actual);
    verify(publisher).publish(actual);
}
```

Đây là **biến thể thay thế** đặt trong lớp test có cùng `rates`, `publisher`, `sut` và `@BeforeEach` như mục 5; muốn dùng cần thêm `QuoteCase` và factory vào lớp. Cách này vẫn tạo dữ liệu thật, không mock record. Record làm tham số cũng có `toString()` mặc định hữu ích khi JUnit hiển thị dữ liệu; nếu cần tên đẹp, có thể đưa nhãn kịch bản vào cấu hình hiển thị phù hợp.

**Chú ý:** record có field final nhưng chỉ **bất biến nông**. Nếu một ca test chứa `List` mutable và các lượt cùng chia sẻ danh sách, vẫn có nguy cơ nhiễm trạng thái. Ưu tiên dữ liệu immutable và tạo dữ liệu riêng cho mỗi lượt nếu có thao tác thay đổi.

## 9. Giá trị null, kiểu dữ liệu và thời điểm tiêu thụ Stream

### Null trong Arguments.of

Factory có thể dùng `null` để kiểm thử validation, như `Arguments.of("null zone", "ORD-4", null, 1)` trong ví dụ hoàn chỉnh. Với một bộ tham số chỉ gồm **một giá trị null**, hãy tránh cú pháp varargs dễ gây nhầm:

```java
// An toàn khi muốn một đối số duy nhất có giá trị null.
Arguments.of((Object) null)
```

Cách ép thành `Object` cho biết đây là **một phần tử null**, không phải một mảng varargs null. JUnit còn có `@NullSource`, `@EmptySource` và `@NullAndEmptySource` phù hợp với nhiều trường hợp một tham số đơn giản; không cần `@MethodSource` chỉ để gửi một giá trị null.

### Kiểu dữ liệu phải phù hợp

Ví dụ factory trả `9_000L` cho tham số `long`. Khi overload, generic hoặc conversion khiến loại dữ liệu quan trọng, hãy dùng đúng literal và kiểu Java; đừng dựa vào việc tự ép một `String` thành `long` trong JUnit nếu không có converter tương ứng.

`Stream<Arguments>` hỗ trợ nhiều kiểu dữ liệu, nhưng mỗi dòng vẫn phải có số đối số thích hợp với chữ ký test. Nếu đổi chữ ký test, cập nhật factory ngay; nếu số cột lớn, một record `QuoteCase` có thể giảm nhầm lẫn.

### Không đặt trạng thái thay đổi trong Stream

`Stream` có cơ chế **lazy evaluation**; một số công việc trong pipeline có thể chỉ được thực hiện khi JUnit tiêu thụ nguồn. Vì vậy đừng viết factory dùng side effect như tăng biến toàn cục, gọi mạng, mở DB hay cấu hình mock và giả định nó chạy tại một thời điểm cụ thể.

Một factory tốt trả dữ liệu xác định trước và không phụ thuộc thứ tự test. Với dữ liệu từ file, nên tạo một cách rõ ràng, xử lý tài nguyên đúng lifecycle và tránh làm file trở thành trạng thái dùng chung được ghi bởi test. Test nhiều dữ liệu không đồng nghĩa phải kết nối hệ thống thật để tạo bộ dữ liệu.

## 10. Kỳ vọng độc lập với thuật toán của SUT

Một lỗi kiểm thử dễ bị bỏ qua là tính `expectedTotalVnd` bằng **chính công thức hoặc helper của SUT** ngay trong factory:

```java
// Phản ví dụ nếu đây là chính quy tắc cần kiểm tra:
static Stream<Arguments> weakCases() {
    long baseFee = 9_000L;
    long expected = baseFee + ShippingQuoteService.HANDLING_FEE_VND;
    return Stream.of(
            Arguments.of("ORD-1", "CITY", 1, baseFee, expected)
    );
}
```

Đoạn này là **phản ví dụ về ý tưởng**, không phải mã độc lập có thể biên dịch: trong SUT ở mục 4, hằng `HANDLING_FEE_VND` là `private`. Tách hay làm public hằng đó chỉ để test sử dụng sẽ khiến kỳ vọng bị buộc vào chi tiết triển khai. Nếu nghiệp vụ đúng là cộng 2.500 VND, hãy khai báo kỳ vọng **11.500 VND** một cách tường minh trong test case.

Với những quy tắc phức tạp, có thể tính kỳ vọng từ **một mô hình tham chiếu độc lập**, ví dụ bảng chuẩn của nghiệp vụ, nhưng không copy gần như toàn bộ thuật toán production sang source. Một lỗi dùng chung trong công thức thực và công thức kỳ vọng có thể khiến test vẫn xanh.

### Đưa biên và tình huống lỗi vào dữ liệu

Một factory có ích nên thể hiện **phân loại tương đương và giá trị biên**:

| Nhóm | Dữ liệu ví dụ | Hành vi kỳ vọng |
| --- | --- | --- |
| Đầu vào hợp lệ | `CITY`, 1 kg, phí cơ bản `9_000L` | Trả tổng `11_500L` và phát báo giá. |
| Phí cơ bản bằng 0 | `CITY`, 2 kg, phí `0L` | Tổng vẫn bằng phí xử lý `2_500L`, nếu hợp đồng cho phép. |
| Khối lượng bằng 0 | `weightKg = 0` | `IllegalArgumentException`, không gọi collaborator. |
| Vùng là `null` | `zone = null` | Từ chối trước I/O. |
| Gateway trả phí âm | `baseFeeVnd = -1L` | `IllegalStateException`, không phát báo giá. |
| Giá trị quá lớn | Gần giới hạn `long` | Cần chính sách overflow; ở ví dụ, `Math.addExact` sẽ ném `ArithmeticException`. |

Không nhất thiết nhồi tất cả nhóm vào một parameterized test có nhiều nhánh `if`. **Tách các hợp đồng thành những test method riêng** (thành công, validation, lỗi gateway) sẽ dễ đọc hơn và giúp Mockito strict stubbing hoạt động rõ ràng.

## 11. JUnit lifecycle, PER_CLASS và chạy song song

### Vì sao PER_CLASS có thể gây bối rối?

Với cấu hình mặc định `PER_METHOD`, mỗi lượt invocation thường có test instance mới; `@BeforeEach` và `MockitoExtension` chuẩn bị fixture tương ứng. Nhưng JUnit cho phép `@TestInstance(TestInstance.Lifecycle.PER_CLASS)` để dùng **một test instance** cho nhiều lượt, đồng thời cho phép factory `@MethodSource` không static trong cùng lớp.

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PerClassExample {
    // Một instance của test class có thể được chia sẻ.
    // Cần đặc biệt cẩn thận với mutable fields giữa các lượt.
}
```

Đây là đoạn mô tả lifecycle, không phải lớp test độc lập. **Không chọn PER_CLASS chỉ để tránh viết `static` cho MethodSource.** Khi nhiều lượt sử dụng chung test instance, những field mutable tự tạo hoặc bộ đếm dùng chung có thể tích lũy trạng thái, nhất là khi test được chạy song song. Dù MockitoExtension quản lý `@Mock`, bạn không nên dựa vào trạng thái field dùng chung để truyền thông tin giữa các lượt.

### Tránh mock static, mock dùng chung và reset giữa các lượt

Một cách viết nguy hiểm:

```java
// Phản ví dụ — mock dùng chung qua nhiều ca test.
static final RateGateway SHARED_RATES = mock(RateGateway.class);
```

Nếu nhiều lần chạy cùng stub/verify/reset lên `SHARED_RATES`, lịch sử lời gọi và cấu hình có thể chồng lấn. Test có thể xanh khi chạy riêng nhưng đỏ khi chạy cả suite hoặc song song. Cách phù hợp là `@Mock` instance field do MockitoExtension quản lý theo lượt test.

Cũng không cần dùng `reset(rates)` hoặc `clearInvocations(rates)` trong `@AfterEach` của từng lượt. Xóa lịch sử để “làm sạch” không thay thế việc **khởi tạo fixture độc lập**; nó còn có thể che tương tác sai hoặc làm mất dấu vết cần kiểm tra.

### Khi SUT bất đồng bộ

Nếu `sut.quote(...)` chuyển sang executor và xuất bản sự kiện về sau, `verifyNoInteractions(publisher)` ngay sau khi scheduling có thể không chứng minh hành vi “không bao giờ publish”. Hãy đợi công việc hoàn tất qua `Future`/completion signal hoặc executor có thể điều khiển, rồi verify trên trạng thái đã ổn định. Không dùng `Thread.sleep(...)` tùy ý để phụ thuộc thời gian.

## 12. Kết hợp @MethodSource với matcher, verify và captor đúng mức

Khi nhiều tham số được đưa vào mock, Mockito matcher giúp khớp điều kiện:

```java
// Một cách stubbing hợp lệ nếu có các matcher cần thiết.
when(rates.baseFeeVnd(
        eq(zone),
        eq(weightKg)))
    .thenReturn(baseFeeVnd);
```

Đoạn này nằm trong test method đã có biến `zone`, `weightKg`, `baseFeeVnd` và các import `eq`, `when`. Trong ví dụ chính, `when(rates.baseFeeVnd(zone, weightKg))` đã đủ rõ, vì không cần matcher. **Nếu một vị trí đã dùng matcher trong cùng invocation, các vị trí còn lại cũng phải dùng matcher**.

### Khi nào dùng ArgumentCaptor?

Nếu SUT tạo một đối tượng phức tạp và test cần kiểm tra một số trường, thay dòng verify publisher bằng:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<ShippingQuote> captor =
        ArgumentCaptor.forClass(ShippingQuote.class);

verify(publisher).publish(captor.capture());
ShippingQuote published = captor.getValue();

assertEquals(orderId, published.orderId());
assertEquals(expectedTotalVnd, published.totalFeeVnd());
```

Đây là **trích đoạn bên trong test sau khi đã chạy SUT**. Nó không thay thế kiểm tra những trường khác nếu chúng cũng thuộc hợp đồng. Với `ShippingQuote` là record và mọi giá trị đã biết, `verify(publisher).publish(expected)` đơn giản hơn.

### Không verify chi tiết triển khai không cần thiết

Một parameterized test có nhiều bộ dữ liệu không có nghĩa cần kiểm tra mọi lần gọi helper, mọi log hoặc mọi thao tác mapper. Chỉ giữ những assertion giúp phát hiện lỗi nghiệp vụ:

- Kết quả báo giá đúng.
- Gateway được hỏi với vùng và khối lượng đúng **nếu tương tác đó là hợp đồng cần bảo vệ**.
- Publisher nhận đúng sự kiện khi thành công.
- Publisher không được gọi khi validation hoặc gateway thất bại.

`verifyNoMoreInteractions(...)` trên tất cả mock và `times(1)` cho mọi helper chỉ vì muốn test “chặt” thường gây test dễ vỡ khi refactor. Trong ví dụ chính, `verify(publisher).publish(expected)` mặc định đã yêu cầu đúng một lần với đối số khớp.

## 13. Khi nào chọn @MethodSource, @CsvSource hay test thường?

| Tình huống | Công cụ nên cân nhắc | Lý do |
| --- | --- | --- |
| Một phương thức có 2–3 trường hợp nổi bật | `@Test` riêng hoặc `@ParameterizedTest` | Ưu tiên sự rõ ràng, tránh trừu tượng hóa quá sớm. |
| Một tham số dạng chuỗi/số đơn giản | `@ValueSource` | Ít boilerplate hơn factory. |
| Vài cột literal đơn giản, không có object phức tạp | `@CsvSource` | Bảng dữ liệu gọn. |
| Đối số gồm record, enum, `null`, nhiều kiểu dữ liệu hoặc quy tắc tạo ca | `@MethodSource` | Java type-safe hơn so với chuỗi CSV và biểu đạt linh hoạt. |
| Kịch bản khác nhau về logic/thứ tự tương tác | Nhiều test method riêng | Không dùng một `if/else` khổng lồ trong test theo dữ liệu. |
| Nhiều bài test cần dùng cùng bảng dữ liệu thuần | Factory bên ngoài hoặc helper trả immutable cases | Dùng chung dữ liệu nhưng **không dùng chung mock**. |

Không có quy tắc “mọi bài unit test đều nên parameterized”. Khi các dòng dữ liệu cần những nhánh Arrange/Assert hoàn toàn khác nhau, chia thành test riêng có tên nghiệp vụ sẽ dễ chẩn đoán hơn.

## 14. Checklist khi thiết kế bài test có @MethodSource

Trước khi hoàn thành một parameterized test dùng Mockito, hãy kiểm tra:

1. **Factory chỉ tạo dữ liệu?** Không `mock`, không `when`, không gọi SUT hoặc I/O trong `@MethodSource`.
2. **Mỗi dòng có nhãn kịch bản?** `@ParameterizedTest(name = "[{index}] {0}")` giúp biết dòng nào lỗi.
3. **Số lượng, thứ tự và kiểu tham số đúng?** Đặc biệt `null`, `int`/`long` và overload.
4. **Mock được khởi tạo ở vòng đời test?** Dùng `@ExtendWith(MockitoExtension.class)`, `@Mock` và `@BeforeEach` cho SUT.
5. **Chỉ stub điều cần dùng trong ca hiện tại?** Tránh `UnnecessaryStubbingException` và giảm phụ thuộc setup.
6. **Kỳ vọng độc lập với implementation?** Dùng dữ liệu chuẩn nghiệp vụ, tránh gọi helper production để tính expected.
7. **Assert trước rồi verify có ý nghĩa?** Kiểm tra đầu ra, exception và tác dụng phụ quan trọng.
8. **Không xóa history để “cách ly” các dòng?** Hãy tạo fixture mới, không dùng mock static/shared và `reset` bừa bãi.
9. **Không dùng dữ liệu mutable chia sẻ giữa các lượt?** Dùng record/immutable collections hoặc tạo bản riêng.
10. **Nếu chạy song song/bất đồng bộ, điểm quan sát có xác định?** Kiểm soát executor và đợi hoàn tất trước khi verify.

## 15. Bài tập tự kiểm tra

**Bài 1.** `@MethodSource` nên trả gì nếu test có chữ ký `void test(String zone, int weightKg, long expected)` và cần hai bộ dữ liệu?

**Gợi ý:**

```java
static Stream<Arguments> cases() {
    return Stream.of(
            Arguments.of("CITY", 1, 11_500L),
            Arguments.of("REMOTE", 3, 29_500L)
    );
}
```

Cần gắn `@ParameterizedTest` và `@MethodSource("cases")` lên test method. Factory không cần tạo mock.

**Bài 2.** Vì sao không nên đặt `RateGateway rates = mock(RateGateway.class)` trong factory rồi truyền cùng mock cho mọi dòng?

**Đáp án:** Nhiều lượt sẽ chia sẻ stubbing và lịch sử tương tác trên một object; dễ phụ thuộc thứ tự, race khi chạy song song và lẫn trách nhiệm dữ liệu với fixture. Mock nên thuộc từng lượt test.

**Bài 3.** Một nhóm test validation không hề gọi rate gateway, nhưng `@BeforeEach` luôn stub hai mức phí. Điều gì có thể xảy ra?

**Đáp án:** Mockito strict stubbing có thể báo stub không được sử dụng. Nên chỉ tạo SUT trong `@BeforeEach` và cấu hình `when(...)` tại nhóm test thực sự gọi gateway.

**Bài 4.** Một ca dữ liệu có `baseFeeVnd = 9_000L` và phí xử lý nghiệp vụ là 2.500 VND. Tổng kỳ vọng nên được ghi như thế nào để tránh chia sẻ lỗi với SUT?

**Đáp án:** Khai báo độc lập `11_500L` trong bộ dữ liệu, thay vì gọi lại phương thức/công thức nội bộ của SUT để tự tạo kỳ vọng.

**Bài 5.** Trong `@MethodSource`, cách đưa một giá trị null duy nhất vào `Arguments.of` cho rõ ý nghĩa là gì?

**Đáp án:** `Arguments.of((Object) null)`, hoặc dùng `@NullSource` nếu đó là một phép kiểm thử đơn tham số phù hợp.

**Bài 6.** `@TestInstance(PER_CLASS)` có phải cách bắt buộc để `@MethodSource` hoạt động không?

**Đáp án:** Không. Mặc định `PER_METHOD` hoạt động tốt với factory `static`. `PER_CLASS` có thể cho phép factory instance nhưng cũng làm việc chia sẻ mutable fields phức tạp hơn.

**Bài 7.** Test thành công đã assert `ShippingQuote` đúng. Khi nào nên thêm `verify(publisher).publish(expected)`?

**Đáp án:** Khi việc phát đúng báo giá là **tác dụng phụ nghiệp vụ quan trọng**; kết quả trả về đúng không tự chứng minh publisher nhận đúng sự kiện.

**Bài 8.** Một factory tạo dữ liệu bằng `Stream.generate(...)` và dùng biến đếm global để sinh ca tiếp theo. Vì sao dễ gây vấn đề?

**Đáp án:** Việc tiêu thụ stream có thể xảy ra theo cơ chế lazy, dữ liệu phụ thuộc trạng thái và thứ tự, còn test song song dễ tranh chấp. Nên tạo tập dữ liệu xác định trước, không có side effect.

**Bài 9.** Một `@ParameterizedTest` có mười dòng nhưng mỗi dòng cần một loại exception và verification khác nhau. Có nên thêm nhiều `if/else` trong thân test?

**Đáp án:** Thường nên **tách các nhóm theo hợp đồng** thành nhiều parameterized test hoặc `@Test` riêng: thành công, dữ liệu sai và lỗi gateway. Điều này giúp test và stubbing dễ đọc.

## Ghi nhớ

**`@MethodSource` dùng để truyền dữ liệu thuần vào `@ParameterizedTest`, không dùng để tạo hoặc chia sẻ Mockito mock.** Với JUnit 5, hãy để `MockitoExtension` chuẩn bị mock cho lượt thực thi, dựng SUT thật bằng `@BeforeEach`, cấu hình `when(...)` ngay trong test phù hợp và dùng `assertEquals`/`assertThrows`/`verify` theo hợp đồng nghiệp vụ. Nguồn dữ liệu độc lập, bất biến và có giá trị kỳ vọng rõ ràng sẽ giúp một bộ kiểm thử chạy được nhiều ca mà không bị nhiễm stubbing, trạng thái dùng chung hoặc chi tiết triển khai khi refactor.
