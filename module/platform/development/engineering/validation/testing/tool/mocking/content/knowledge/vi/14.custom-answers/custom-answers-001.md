# thenAnswer và dữ liệu của một InvocationOnMock

Trong chương **Answer tùy biến** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta tiếp tục thực hành dùng **test double** và **Mockito** để cô lập phụ thuộc trong unit test Java. `thenReturn(...)` phù hợp khi một collaborator cần trả lời bằng một giá trị cố định. Nhưng có trường hợp phản hồi phải phụ thuộc vào **tham số thực tế mà SUT truyền vào**, hoặc một lời gọi cần kích hoạt hành vi mô phỏng như ghi nhận sự kiện hay báo lỗi theo điều kiện. Khi đó, Mockito cung cấp **`thenAnswer(...)`** và giao diện **`Answer<T>`**.

Đối số lambda của `Answer<T>` là một **`InvocationOnMock`**: đối tượng mô tả lời gọi hiện tại tới mock. Qua nó, ta có thể đọc các tham số, biết phương thức được gọi, xác định mock nhận lời gọi và trả về dữ liệu hoặc ném ngoại lệ theo kịch bản. Tuy nhiên, **Answer vẫn là cách cấu hình collaborator**, không phải nơi để viết lại logic nghiệp vụ của đối tượng đang kiểm thử (SUT).

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thời điểm `thenAnswer` được thực thi và khác biệt với `thenReturn`.
2. Lấy dữ liệu từ `InvocationOnMock` bằng `getArgument(...)`, `getArguments()`, `getMethod()` và `getMock()`.
3. Tạo **phản hồi động**, mô phỏng lỗi và áp dụng `doAnswer(...)` cho phương thức `void`.
4. Dùng `when(...).thenAnswer(...)` với argument matcher đúng cách, tránh lỗi kiểu dữ liệu và giá trị `null`.
5. Chọn một Answer tối giản, stub cố định, fake hoặc `ArgumentCaptor` sao cho test có ý nghĩa và không dễ vỡ khi refactor.

## 1. Từ stubbing cố định đến Answer tùy biến

Giả sử `RateGateway` là cổng lấy phí vận chuyển ngoài hệ thống:

```java
interface RateGateway {
    long baseFeeVnd(String zone, int weightKg);
}
```

Với một kịch bản cố định, stub trực tiếp là đủ:

```java
when(rates.baseFeeVnd("CITY", 2)).thenReturn(14_000L);
```

Nếu test muốn cùng một mock trả phí phụ thuộc vào khối lượng, có thể dùng `thenAnswer`:

```java
when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> {
            int weightKg = invocation.getArgument(1);
            return weightKg * 7_000L;
        });
```

Trong ví dụ này:

- `eq("CITY")` và `anyInt()` là **argument matcher** của Mockito. Lời gọi phù hợp mới chọn stubbing này.
- Khi code thực sự gọi `rates.baseFeeVnd("CITY", 2)`, Mockito truyền thông tin lời gọi vào lambda.
- `invocation.getArgument(1)` đọc tham số thứ hai (chỉ số bắt đầu từ **0**).
- Answer trả `14_000L` cho 2 kg, `21_000L` cho 3 kg. Phương thức có kiểu trả về `long` nên kết quả trả từ lambda phải phù hợp kiểu đó.

| Đặc điểm | `thenReturn(value)` | `thenAnswer(invocation -> ...)` |
| --- | --- | --- |
| Dữ liệu trả về | Giá trị đã biết khi cấu hình stub | Tính hoặc lựa chọn tại thời điểm mock được gọi |
| Đọc tham số lời gọi | Không | Có, thông qua `InvocationOnMock` |
| Độ phức tạp | Thấp; dễ đọc | Cao hơn; cần quản lý điều kiện và kiểu dữ liệu |
| Dùng khi | Một kịch bản có phản hồi cố định | Một test cần phản hồi thay đổi theo đầu vào/callback |
| Rủi ro | Cấu hình quá nhiều stub chồng lấn | Viết logic giả quá phức tạp hoặc vô tình lặp lại logic của SUT |

**Quy tắc thực hành:** nếu `thenReturn(...)` diễn đạt đủ hành vi cần mô phỏng, hãy dùng nó. `thenAnswer(...)` hữu ích khi phản hồi động tạo ra một kịch bản kiểm thử rõ ràng mà các stub cố định sẽ khó đọc hoặc lặp lại nhiều lần.

## 2. `Answer<T>` hoạt động vào thời điểm nào?

`Answer<T>` có một phương thức chính:

```java
T answer(InvocationOnMock invocation) throws Throwable;
```

Mockito chấp nhận lambda vì `Answer<T>` là functional interface. Với stub:

```java
when(rates.baseFeeVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String zone = invocation.getArgument(0);
            int weight = invocation.getArgument(1);
            return "CITY".equals(zone)
                    ? weight * 7_000L
                    : weight * 16_000L;
        });
```

Lambda **chưa được thực thi để tạo phí cho mỗi yêu cầu** tại thời điểm khai báo `thenAnswer`. Nó được gọi mỗi khi SUT hoặc test gọi **một invocation khớp** trên mock sau khi stub đã được cấu hình.

```mermaid
flowchart LR
    A["Arrange: tạo mock và gắn thenAnswer"] --> B["Act: SUT gọi rateGateway"]
    B --> C{"Invocation có khớp matcher?"}
    C -->|Có| D["Mockito gọi Answer.answer(invocation)"]
    D --> E["Đọc tham số, tính phản hồi / ném lỗi"]
    E --> F["SUT nhận phản hồi"]
    C -->|Không| G["Xét stub khác hoặc default answer"]
```

Lưu ý rằng nếu không có stub phù hợp, một mock thông thường trả giá trị mặc định theo Mockito, ví dụ `0L` cho `long`; với cấu hình strict stubbing, một số trường hợp dùng sai đối số cũng có thể bị phát hiện. Đừng dựa vào giá trị mặc định để mô phỏng kịch bản nghiệp vụ quan trọng.

### Viết một `Answer<Long>` có kiểu tường minh

```java
import org.mockito.stubbing.Answer;

Answer<Long> cityRate = invocation -> {
    int weightKg = invocation.getArgument(1, Integer.class);
    return Math.multiplyExact((long) weightKg, 7_000L);
};

when(rates.baseFeeVnd(eq("CITY"), anyInt())).thenAnswer(cityRate);
```

Đoạn trên là **trích đoạn đặt trong phương thức test** khi đã có mock `rates` và static imports `eq`, `anyInt`, `when`. Một `Answer<Long>` tường minh hữu ích khi cần đặt tên cho phản hồi có thể dùng lại trong cùng test. Trong nhiều ca đơn giản, lambda viết trực tiếp sau `thenAnswer` ngắn hơn.

## 3. Dữ liệu có sẵn trong `InvocationOnMock`

`InvocationOnMock` mô tả **một lời gọi đang được xử lý**. Các phương thức đáng biết:

| Phương thức | Trả về | Tình huống sử dụng |
| --- | --- | --- |
| `getArgument(int index)` | Đối số tại chỉ số bắt đầu từ 0, với kiểu generic được suy ra hoặc ép kiểu lúc chạy | Đọc `zone`, `weightKg` từ `baseFeeVnd(zone, weightKg)`. |
| `getArgument(int index, Class<T> clazz)` | Đối số được ép về kiểu chỉ rõ | Làm rõ kiểu `Integer` hoặc `String` trong lambda phức tạp. |
| `getArguments()` | Mảng `Object[]` của các đối số; Mockito xử lý varargs theo cách biểu diễn invocation | Cần đọc nhiều đối số động hoặc phục vụ chẩn đoán. |
| `getRawArguments()` | Mảng đối số ở dạng thô (hữu ích khi phân biệt cách biểu diễn tham số varargs) | Công cụ hoặc test đặc biệt quan tâm chữ ký varargs. |
| `getMethod()` | `java.lang.reflect.Method` đã được gọi | Chẩn đoán tên phương thức, thông tin phản chiếu. |
| `getMock()` | Đối tượng mock nhận lời gọi | Chẩn đoán đúng mock nhận invocation. |
| `callRealMethod()` | Kết quả khi gọi triển khai thực, nếu có thể | Trường hợp partial mocking đặc biệt; cần cân nhắc tác dụng phụ. |

Ví dụ truy cập dữ liệu:

```java
when(rates.baseFeeVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String zone = invocation.getArgument(0, String.class);
            int weightKg = invocation.getArgument(1, Integer.class);

            // Cùng dữ liệu cũng có thể được đọc qua getArguments().
            Object[] allArgs = invocation.getArguments();
            String zoneFromArray = (String) allArgs[0];

            if (!zone.equals(zoneFromArray)) {
                throw new IllegalStateException("Inconsistent invocation");
            }
            long pricePerKg = "CITY".equals(zone) ? 7_000L : 16_000L;
            return Math.multiplyExact((long) weightKg, pricePerKg);
        });
```

Đoạn trên cố ý dùng cả hai API để minh họa, **không phải cách viết ngắn gọn nhất**. Trong test thật, chỉ cần `getArgument(0)` và `getArgument(1)`.

### Các chỉ số và kiểu đối số

Với chữ ký `baseFeeVnd(String zone, int weightKg)`:

- `getArgument(0)` là vùng vận chuyển; `getArgument(1)` là khối lượng.
- Đọc `getArgument(2)` sẽ vượt số tham số của method và gây lỗi.
- Dù `weightKg` khai báo kiểu nguyên thủy `int`, phần tử trong `Object[]` là `Integer` do autoboxing.
- Với giá tiền kiểu `long`, hãy dùng literal `7_000L` và phép toán kiểu `long` để tránh tràn số nguyên trung gian.
- `getArgument(0, Integer.class)` sai nếu đối số thực ở vị trí 0 là `String`; typed overload không tự chuyển đổi kiểu nghiệp vụ.

### `getMethod()` và `getMock()` dùng để làm gì?

Hai phương thức này hữu ích nhất khi **chẩn đoán một invocation**, ví dụ cần xem mock đã nhận phương thức nào hoặc lưu dấu vết khi viết cơ sở hạ tầng kiểm thử:

```java
// Minh họa API trong một Answer; không cần cho test nghiệp vụ đơn giản.
String methodName = invocation.getMethod().getName();
Object receivingMock = invocation.getMock();
Object[] actualArguments = invocation.getArguments();
```

`getMethod()` trả về metadata về phương thức được gọi trên mock, **không phải** phương thức của SUT đã dẫn đến lời gọi đó. `getMock()` trả đối tượng mock nhận lời gọi. Thông thường, nếu chỉ muốn biết `feeFor(...)` đã được gọi đúng đối số hay chưa, `verify(rates).baseFeeVnd(...)` rõ nghĩa hơn việc tự lập một bộ ghi log từ `getMethod()` và `getArguments()`.

Với method nhận `String... values` hoặc một mảng varargs, khác biệt giữa `getArguments()` và `getRawArguments()` có thể đáng quan tâm. Đối với API thông thường có tham số cố định, hãy ưu tiên `getArgument(index)`; đừng viết test phụ thuộc vào hình thức lưu trữ của mảng varargs nếu hợp đồng không yêu cầu.

## 4. Ví dụ thực tế: tính báo giá qua cổng phí động

Giả sử `ShippingQuoteService` phải kiểm tra đầu vào, lấy **phí cơ bản** từ một cổng vận chuyển bên ngoài rồi cộng **phí xử lý cố định 5.000 VND** và gửi báo giá. Ta muốn test với nhiều vùng/khối lượng mà không tạo cổng HTTP hay database thật.

### Mã sản xuất (Java 17)

Các interface, record và lớp có thể đặt trong các file riêng cùng package:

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
    private static final long HANDLING_FEE_VND = 5_000L;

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
            throw new IllegalStateException("Invalid external rate");
        }

        long total = Math.addExact(baseFee, HANDLING_FEE_VND);
        ShippingQuote quote =
                new ShippingQuote(orderId, zone, weightKg, total);
        publisher.publish(quote);
        return quote;
    }
}
```

Ở đây, **SUT** là `ShippingQuoteService` thật. `RateGateway` là **stub có phản hồi động**; `QuotePublisher` là mock dùng kiểm tra tương tác phát báo giá. Phí theo vùng/khối lượng trong Answer chỉ **mô phỏng dữ liệu của nhà cung cấp ngoài**, còn quy tắc cộng phí xử lý là logic thật của SUT được test.

### JUnit 5 và Mockito: ba ca kiểm thử

Giả sử dự án đã khai báo JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Đặt lớp test cùng package với mã sản xuất:

```java
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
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
        // Mỗi test dùng một SUT thật và mock mới.
        sut = new ShippingQuoteService(rates, publisher);
    }

    @Test
    void createsQuotesUsingDynamicRateAnswer() {
        // Arrange: phản hồi phụ thuộc vào đối số thực của từng invocation.
        when(rates.baseFeeVnd(anyString(), anyInt()))
                .thenAnswer(invocation -> {
                    String zone = invocation.getArgument(0);
                    int weightKg = invocation.getArgument(1);
                    long ratePerKg = switch (zone) {
                        case "CITY" -> 7_000L;
                        case "REMOTE" -> 16_000L;
                        default -> throw new IllegalArgumentException(
                                "Unknown zone");
                    };
                    return Math.multiplyExact((long) weightKg, ratePerKg);
                });

        // Act: một stub động phục vụ hai lượt gọi SUT.
        ShippingQuote city = sut.quote("ORD-1", "CITY", 2);
        ShippingQuote remote = sut.quote("ORD-2", "REMOTE", 3);

        // Assert: SUT cộng 5.000 VND xử lý vào phí cơ bản.
        assertEquals(
                new ShippingQuote("ORD-1", "CITY", 2, 19_000L),
                city);
        assertEquals(
                new ShippingQuote("ORD-2", "REMOTE", 3, 53_000L),
                remote);

        // Publisher nhận đúng những báo giá có ý nghĩa nghiệp vụ.
        verify(publisher).publish(city);
        verify(publisher).publish(remote);
    }

    @Test
    void doAnswerCanObserveCallsToVoidPublisher() {
        // Arrange: mức phí cố định đủ cho ca kiểm thử này.
        when(rates.baseFeeVnd("CITY", 2)).thenReturn(14_000L);
        List<ShippingQuote> observed = new ArrayList<>();

        // publish là void nên dùng doAnswer.
        doAnswer(invocation -> {
            ShippingQuote value =
                    invocation.getArgument(0, ShippingQuote.class);
            observed.add(value);
            return null; // Answer cho phương thức void.
        }).when(publisher).publish(any(ShippingQuote.class));

        // Act
        ShippingQuote result = sut.quote("ORD-3", "CITY", 2);

        // Assert: kết quả và dữ liệu publisher đã nhận.
        assertEquals(
                new ShippingQuote("ORD-3", "CITY", 2, 19_000L),
                result);
        assertEquals(List.of(result), observed);
    }

    @Test
    void dynamicAnswerCanReportGatewayError() {
        // Arrange: mô phỏng cổng vận chuyển từ chối kiện quá nặng.
        when(rates.baseFeeVnd(eq("REMOTE"), anyInt()))
                .thenAnswer(invocation -> {
                    int weightKg = invocation.getArgument(1);
                    if (weightKg > 5) {
                        throw new IllegalStateException("Rate unavailable");
                    }
                    return weightKg * 16_000L;
                });

        // Act + Assert: lỗi của collaborator được truyền ra từ SUT.
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quote("ORD-4", "REMOTE", 7));
        assertEquals("Rate unavailable", error.getMessage());

        // Không phát báo giá khi không nhận được phí hợp lệ.
        verifyNoInteractions(publisher);
    }
}
```

**Điều được chứng minh:**

- Ca 1 minh họa rõ thời điểm `thenAnswer` chạy: cùng một lambda xử lý `("CITY", 2)` và `("REMOTE", 3)`, nhưng kết quả cuối vẫn được SUT tính và xác minh bằng assertion.
- Ca 2 dùng `doAnswer` vì `publish(...)` trả `void`. Lambda ghi nhận giá trị collaborator nhận được, sau đó test kiểm tra danh sách đã quan sát.
- Ca 3 ném ngoại lệ từ Answer khi tham số thực vượt ngưỡng. Test xác nhận SUT không xuất bản báo giá sau lỗi.
- Mỗi ca test chỉ tạo các phản hồi cần thiết. Mockito giúp điều khiển môi trường; **quy tắc cộng phí và việc chặn xuất bản sau lỗi** được kiểm tra trên SUT thật.

Ở ca 2, nếu chỉ cần kiểm tra một báo giá đã được gửi, `verify(publisher).publish(result)` hoặc `ArgumentCaptor` thường **gọn hơn** việc tự xây danh sách `observed`. `doAnswer` đáng dùng khi callback mô phỏng hoặc hiệu ứng tùy biến thật sự cần cho kịch bản.

## 5. `thenAnswer` và `doAnswer` khác nhau thế nào?

Cả hai có thể chạy một `Answer` khi mock nhận lời gọi, nhưng cách **gắn** Answer khác nhau.

| API | Mẫu sử dụng | Khi nào dùng |
| --- | --- | --- |
| `when(mock.method(...)).thenAnswer(answer)` | Phương thức trả về giá trị. | Phản hồi động phụ thuộc đối số; phần lớn stub thông thường. |
| `doAnswer(answer).when(mock).method(...)` | Phương thức trả về giá trị **hoặc `void`**. | Stub `void`, hoặc cấu hình spy mà không chạy phương thức thật tại thời điểm stubbing. |

Đối với phương thức `void`:

```java
// ĐÚNG: publish trả void.
doAnswer(invocation -> {
    ShippingQuote event = invocation.getArgument(0);
    // Có thể ghi nhận sự kiện hoặc thực hiện callback mô phỏng.
    return null;
}).when(publisher).publish(any(ShippingQuote.class));

// SAI về cú pháp Java: void không phải biểu thức có giá trị.
// when(publisher.publish(any(ShippingQuote.class)))
//         .thenAnswer(invocation -> null);
```

Với mock thông thường, phương thức `void` mặc định **không thực hiện gì**. Nếu không cần callback hoặc hiệu ứng đặc biệt, không cần viết `doAnswer` chỉ để trả `null`; dùng `verify` hay `ArgumentCaptor` ở giai đoạn Assert là đủ.

### Khi làm việc với spy

Một spy do `Mockito.spy(realObject)` tạo có thể gọi phương thức thật khi stubbing theo cú pháp `when(spy.method(...))`, kể cả khi test chỉ muốn cấu hình một Answer. Nếu phương thức thật có I/O, thay đổi trạng thái hoặc ném ngoại lệ, có thể gây tác dụng phụ ngoài ý muốn ngay trong Arrange.

```java
// Minh họa cơ chế API; giả định spyGateway có phương thức fee(String).
doAnswer(invocation -> 20_000L)
        .when(spyGateway).fee(anyString());
```

Cách `doAnswer(...).when(spy)...` tránh gọi phương thức thật trong **bước thiết lập stub**. Những lời gọi spy không được stub vẫn có thể chạy hành vi thật, nên cần kiểm tra kỹ ranh giới tác dụng phụ. Khi chỉ muốn cô lập gateway ngoài hệ thống, mock qua interface thường rõ ràng hơn spy.

## 6. Kết hợp Answer với argument matcher

Một `Answer` chỉ xử lý **lời gọi khớp stub**. Vì vậy, độ rộng của matcher là một phần thiết kế test.

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

// Khớp mọi khối lượng int hợp lệ về kiểu với vùng CITY.
when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> {
            int weight = invocation.getArgument(1);
            return weight * 7_000L;
        });
```

**Quy tắc Mockito:** khi một vị trí tham số dùng matcher trong cùng một invocation, các vị trí khác cũng phải dùng matcher. Ví dụ:

```java
// ĐÚNG: cả hai vị trí đều dùng matcher.
when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> 7_000L);

// ĐÚNG: không cần matcher, dùng toàn bộ giá trị cụ thể.
when(rates.baseFeeVnd("CITY", 1)).thenReturn(7_000L);

// SAI: trộn literal và matcher.
// when(rates.baseFeeVnd("CITY", anyInt()))
//         .thenAnswer(invocation -> 7_000L);
```

`anyString()` khớp các chuỗi khác `null` trong Mockito hiện đại; `anyInt()` không đại diện cho giá trị `null` của kiểu bao `Integer`. Nếu `null` là một phần hợp đồng của collaborator, cần matcher như `isNull()` hoặc `nullable(String.class)` tương ứng. Trong `ShippingQuoteService`, đầu vào `zone == null` bị chặn trước lời gọi gateway.

**Matcher quá rộng có thể làm test yếu.** Nếu Answer trả một mức phí hợp lý cho **mọi** vùng, một lỗi trong SUT truyền sai vùng có thể không bị phát hiện. Khi hợp đồng cần bảo đảm đúng vùng/khối lượng được gửi tới cổng, hãy thêm `verify(rates).baseFeeVnd("CITY", 2)` hoặc giới hạn matcher sao cho dữ liệu sai không tự tạo phản hồi hợp lệ.

## 7. Dùng `getMethod()`, `getArguments()` và `getMock()` đúng mục đích

Các trường thông tin này hữu ích để hiểu invocation, nhưng không nên biến test thành một bộ so khớp toàn bộ chi tiết nội bộ:

```java
// Trích đoạn trong Answer đã nhận biến invocation.
String method = invocation.getMethod().getName();
Object target = invocation.getMock();
Object[] parameters = invocation.getArguments();

String zone = (String) parameters[0];
int weightKg = (Integer) parameters[1];
```

- `getMethod().getName()` có thể phục vụ thông tin chẩn đoán hoặc một Answer dùng trong công cụ kiểm thử nhiều loại lời gọi.
- `getMock()` xác định instance nào nhận lời gọi, nhất là trong trường hợp một Answer được gắn cho nhiều mock.
- `getArguments()` trả toàn bộ đối số theo thứ tự; `getArgument(index)` thường an toàn và rõ hơn khi biết chữ ký của method.
- `getRawArguments()` hữu ích khi cần biết hình thức raw của tham số varargs; với ví dụ `baseFeeVnd(String, int)` không cần API này.

Nếu mục tiêu chỉ là chứng minh SUT đã gọi phương thức của collaborator đúng đối số, **`verify(mock).method(expected)`** diễn đạt trực tiếp hơn nhiều so với việc đẩy tên phương thức/đối số vào danh sách để tự assert.

### `callRealMethod()` có phải cách mặc định tạo phản hồi không?

Không. `invocation.callRealMethod()` cố chạy phương thức thật nếu có triển khai có thể gọi. Với mock của interface trừu tượng hoặc phương thức không có triển khai thực, cách này có thể không sử dụng được; với spy hoặc method có implementation thật, nó có thể kích hoạt I/O hay thay đổi trạng thái.

Chỉ cân nhắc `callRealMethod()` khi bài test chủ ý cần **partial real behavior** và nắm rõ tác dụng phụ. Nó không cần thiết cho trường hợp cổng API giả lập trả phí vận chuyển.

## 8. Answer có trạng thái: hữu ích nhưng dễ thành fake khó bảo trì

Một Answer có thể đóng trên biến từ phạm vi bên ngoài để đếm lời gọi:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> {
            int callIndex = calls.incrementAndGet();
            return callIndex == 1 ? 7_000L : 8_000L;
        });
```

Cách này mô phỏng một API có phản hồi thay đổi theo lần gọi. Tuy nhiên, nếu test chỉ cần chuỗi giá trị theo thứ tự, cú pháp sau thường rõ hơn:

```java
when(rates.baseFeeVnd("CITY", 1))
        .thenReturn(7_000L, 8_000L);
```

Nếu collaborator cần duy trì **một mô hình trạng thái thật** qua nhiều thao tác (ví dụ kho hàng in-memory cho phép thêm, trừ, đọc số lượng), một **fake** nhỏ có logic minh bạch thường dễ bảo trì hơn một Answer phức tạp gồm nhiều biến và nhánh.

Hãy đặc biệt cẩn thận với **trạng thái dùng chung giữa các test** hoặc code bất đồng bộ: Answer có thể bị gọi từ nhiều luồng nếu SUT chạy song song. Danh sách `ArrayList` hay biến đếm `int` có thể không an toàn luồng. Test nên dùng đối tượng riêng cho mỗi ca, cơ chế đồng bộ thích hợp và một điểm hoàn thành xác định; tránh `Thread.sleep` để đoán thời điểm callback đã chạy.

## 9. Đừng dùng Answer để che giấu lỗi của SUT

Một dấu hiệu nguy hiểm là Answer tính **chính kết quả mà SUT đáng ra phải tính**:

```java
// Phản ví dụ: nếu SUT chịu trách nhiệm cộng phí xử lý,
// không nên đưa cả công thức vào stub khiến SUT chỉ chuyển tiếp kết quả.
// when(rates.baseFeeVnd(anyString(), anyInt()))
//     .thenAnswer(inv -> calculateEverythingIncludingHandlingFee(inv));
```

Trong ví dụ xuyên suốt, Answer mô phỏng **phí cơ bản bên ngoài**; SUT vẫn phải cộng `5_000L` và test assert kết quả. Nếu stub tính cả phí xử lý, test có thể không còn bảo vệ được quy tắc cộng phí của SUT.

Một số sai lầm cần tránh:

| Dấu hiệu | Vì sao có vấn đề? | Cách điều chỉnh |
| --- | --- | --- |
| Trả cùng một giá trị qua Answer không dùng `invocation` | Nhiều code hơn mà không thêm ý nghĩa | Dùng `thenReturn` |
| Assert nội dung lời gọi ngay trong Answer | Lẫn Arrange với Assert; failure có thể khó hiểu | Dùng `verify`/`ArgumentCaptor` sau khi chạy SUT |
| Answer chép gần như toàn bộ thuật toán của SUT | Test có thể tái hiện cùng lỗi hoặc chỉ xác minh stub | Cho stub mô phỏng collaborator, kiểm tra logic SUT thật |
| Dùng `getArguments()[n]` với chỉ số sai | Lỗi ép kiểu hoặc truy cập vượt phạm vi | Dùng `getArgument(n, Type.class)` với chỉ số theo chữ ký |
| Dùng matcher quá rộng | Phản hồi hợp lệ ngay cả khi SUT gửi sai tham số | Thu hẹp matcher hoặc verify tham số quan trọng |
| Tạo Answer có hàng chục nhánh và nhiều biến mutable | Khó biết trạng thái của collaborator | Cân nhắc fake nhỏ với API rõ ràng |
| Dùng `doAnswer` chỉ để ghi nhận tham số của một lời gọi | Tự xây lại công cụ Mockito đã có | Dùng `verify` và `ArgumentCaptor` |
| Spy thực thi phương thức thật lúc cấu hình | Có thể tạo I/O/trạng thái ngoài dự tính | Cân nhắc mock hoặc `doAnswer(...).when(spy)` |

**Hợp đồng mới là thước đo.** Khi refactor thay đổi cách tính bên trong SUT nhưng vẫn tạo báo giá và tương tác chính xác, unit test nên tiếp tục pass. Ngược lại, nếu SUT gửi sai vùng hoặc phát báo giá khi gateway báo lỗi, test phải fail.

## 10. Mẫu lựa chọn công cụ khi viết test

Trước khi dùng `thenAnswer`, hãy đi theo chuỗi câu hỏi sau:

1. **Cần điều khiển dữ liệu trả về của collaborator?** Nếu là một giá trị cố định, dùng `thenReturn`.
2. **Phản hồi cần phụ thuộc đối số hoặc thời điểm gọi?** Dùng `thenAnswer(invocation -> ...)` và đọc `getArgument(...)`.
3. **Phương thức là `void` nhưng cần callback/hành vi giả lập?** Dùng `doAnswer(...).when(mock).voidMethod(...)`.
4. **Chỉ cần chứng minh một lời gọi đã xảy ra với dữ liệu đúng?** Dùng `verify`, giá trị cụ thể hoặc `ArgumentCaptor`; không cần Answer để ghi log.
5. **Collaborator có stateful behavior đáng kể?** Xem xét fake thay vì tích lũy state trong nhiều Answer.
6. **Có trường hợp thất bại?** Cho Answer ném ngoại lệ phù hợp, rồi assert lỗi và việc chặn tác dụng phụ trong test của SUT.
7. **Nếu thay đổi implementation của SUT, test có vẫn bảo vệ đúng hành vi không?** Giảm các kiểm tra không thuộc hợp đồng.

## 11. Tự kiểm tra

**Bài 1.** `RateGateway.baseFeeVnd("CITY", 3)` cần trả `21_000L` theo mức phí 7.000 VND/kg. Viết một `thenAnswer` đọc khối lượng từ invocation.

**Gợi ý:**

```java
when(rates.baseFeeVnd(eq("CITY"), anyInt()))
        .thenAnswer(invocation -> {
            int weight = invocation.getArgument(1);
            return weight * 7_000L;
        });
```

**Bài 2.** Với `foo(String id, long amount)`, `getArgument(0)` và `getArgument(1)` là gì?

**Đáp án:** Chỉ số 0 là `String id`, chỉ số 1 là `long amount`; khi nhìn qua `Object[]`, giá trị `long` được autobox thành `Long`.

**Bài 3.** Vì sao không viết `when(publisher.publish(...)).thenAnswer(...)` nếu `publish` trả về `void`?

**Đáp án:** `void` không tạo giá trị có thể truyền cho `when(...)`. Dùng `doAnswer(...).when(publisher).publish(...)`.

**Bài 4.** Một test dùng Answer để trả về `14_000L` cho mọi invocation và không đọc đối số. Nên dùng API nào?

**Đáp án:** `thenReturn(14_000L)`; phản hồi cố định đơn giản hơn.

**Bài 5.** Test chỉ muốn xác minh event publisher nhận đúng `ShippingQuote`. Có nên dùng `doAnswer` để thêm event vào `List` không?

**Đáp án:** Thường không cần. `verify(publisher).publish(expectedQuote)` đủ nếu `equals` theo giá trị; hoặc `ArgumentCaptor` nếu cần kiểm tra từng trường.

**Bài 6.** Một Answer ném lỗi khi khối lượng vượt 5 kg. Sau khi SUT gọi gateway, test cần kiểm tra thêm gì ngoài `assertThrows`?

**Đáp án:** Nếu hợp đồng yêu cầu không xuất báo giá khi lỗi, thêm `verifyNoInteractions(publisher)` hoặc phép verify âm tính tương đương.

**Bài 7.** Nếu sử dụng `getMethod()` và `getMock()` để ghi log mọi lời gọi, test có tự chứng minh logic SUT đúng không?

**Đáp án:** Không. Đây chủ yếu là metadata invocation. Test phải xác minh đầu ra, ngoại lệ và tác dụng phụ quan trọng theo yêu cầu nghiệp vụ.

## Ghi nhớ

**`thenAnswer` cho phép Mockito tạo phản hồi động từ một `InvocationOnMock` ngay khi mock nhận lời gọi.** `getArgument(...)` đọc tham số, `getArguments()` đọc danh sách tham số, `getMethod()` và `getMock()` cho biết phương thức và đối tượng mock liên quan. Với phương thức `void` cần phản hồi tùy biến, dùng `doAnswer`. Chỉ tạo Answer khi tình huống kiểm thử thật sự cần sự linh hoạt đó; nếu không, `thenReturn`, `verify`, `ArgumentCaptor` hoặc một fake đơn giản sẽ giúp test dễ đọc và bền hơn khi refactor.
