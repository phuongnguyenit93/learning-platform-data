# reset và clearInvocations khác nhau ở phần trạng thái bị xóa

Trong chương **Vòng đời và độ nghiêm ngặt** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java. Khi một mock đã được stub và đã nhận lời gọi, Mockito lưu thông tin phục vụ hai mục đích khác nhau: **cách mock sẽ trả lời trong tương lai** và **những tương tác nào đã xảy ra trong quá khứ**.

Hai API rất dễ bị nhầm là `Mockito.reset(mock)` và `Mockito.clearInvocations(mock)`. Chúng đều xóa **lịch sử lời gọi** dùng cho `verify`, nhưng chỉ `reset` đồng thời xóa **stubbing đã cấu hình**. Chọn sai API có thể khiến test nhận giá trị mặc định không mong muốn, bỏ lọt một tương tác đã xảy ra hoặc tạo ra kết quả phụ thuộc thứ tự thực thi.

> **Phân biệt ngắn gọn:** `clearInvocations` quên những lời gọi đã được ghi nhận nhưng **giữ nguyên câu trả lời đã stub**; `reset` quên cả lời gọi lẫn **câu trả lời đã stub**. Không API nào có nghĩa là “hoàn tác tác dụng phụ nghiệp vụ đã xảy ra”.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **stubbing** và **invocation history** của một Mockito mock.
2. Giải thích kết quả của `reset(...)` và `clearInvocations(...)` đối với `when(...).thenReturn(...)`, `thenThrow(...)`, `doAnswer(...)` và `verify(...)`.
3. Viết các test JUnit 5 chứng minh mock còn trả phản hồi cũ sau `clearInvocations`, nhưng quay lại **default answer** sau `reset`.
4. Hiểu điều gì **không được xóa**: trạng thái của đối tượng thật/spy, tác dụng phụ I/O, biến ở bên ngoài mock và dữ liệu đã lấy ra bằng `ArgumentCaptor`.
5. Biết vì sao nên ưu tiên **mock mới cho từng test**, kết hợp strict stubbing, thay vì lạm dụng hai lệnh xóa trong test nghiệp vụ.

## 1. Hai loại trạng thái cần tách biệt

Một Mockito mock có thể chứa đồng thời:

- **Stubbing**: quy tắc trả lời, chẳng hạn `when(rates.feeFor("CITY")).thenReturn(25_000L)`, hoặc quy tắc ném lỗi `thenThrow(...)`.
- **Invocation history**: các lời gọi Mockito ghi nhận trong quá trình chạy SUT, chẳng hạn `rates.feeFor("CITY")` hay `publisher.publish(quote)`. `verify`, `times`, `never` và `verifyNoInteractions` dựa vào lịch sử này.

Ví dụ:

```java
when(rates.feeFor("CITY")).thenReturn(25_000L); // stubbing

long fee = rates.feeFor("CITY");                // invocation thực tế
assertEquals(25_000L, fee);                    // assertion kết quả
verify(rates).feeFor("CITY");                  // kiểm tra lịch sử
```

Đây là trích đoạn trong một test đã có mock `rates` và các import JUnit/Mockito. Lời gọi dùng để cấu hình stub không có cùng ý nghĩa với lời gọi SUT cần kiểm chứng: **test nên verify hành vi thực tế của SUT**, không kiểm tra quá trình tự tạo mock.

### Bảng so sánh chính xác

| Điều được xem xét | `clearInvocations(mock)` | `reset(mock)` |
| --- | --- | --- |
| Lịch sử các lời gọi đã ghi nhận | **Xóa** | **Xóa** |
| Kết quả `verify` dựa trên các lời gọi trước khi xóa | Không còn quan sát được | Không còn quan sát được |
| `when(...).thenReturn(...)` đã cấu hình | **Giữ** | **Xóa** |
| `thenThrow(...)`, `doThrow(...)`, `thenAnswer(...)` đã cấu hình | **Giữ** | **Xóa** |
| Các lời gọi mới sau thao tác | Được ghi lại từ đầu | Được ghi lại từ đầu |
| Phản hồi khi gọi lại một method từng được stub | Vẫn nhận phản hồi stub | Theo **default answer** của mock, trừ khi stub lại |
| Bản thân đối tượng mock trong biến/constructor | Vẫn là cùng tham chiếu | Vẫn là cùng tham chiếu |
| Trạng thái thật của spy, file, DB hay hệ thống ngoài | **Không hoàn tác** | **Không hoàn tác** |
| Nhu cầu sử dụng trong test đơn giản, độc lập | Hiếm khi cần | Hiếm khi cần |

**Ví dụ default answer:** trên một mock thông thường không có stubbing, method trả `long` thường trả `0L`, `boolean` trả `false`. Với kiểu tham chiếu, câu trả lời mặc định phụ thuộc loại trả về và cấu hình Mockito; không nên mặc định mọi object đều trả `null`. Trên **spy** dùng mặc định gọi phương thức thật, xóa stub không đồng nghĩa “trả 0” mà có thể khiến method thật chạy trở lại.

### Minh họa hai trục độc lập

```mermaid
flowchart TD
    A["Mock đã stub và đã nhận lời gọi"] --> B{"Thao tác quản lý"}
    B -->|"clearInvocations(mock)"| C["Xóa lịch sử invocation<br/>Giữ stubbing"]
    B -->|"reset(mock)"| D["Xóa lịch sử invocation<br/>Xóa stubbing"]
    C --> E["Lời gọi mới: dùng stub cũ<br/>và ghi lịch sử mới"]
    D --> F["Lời gọi mới: dùng default answer<br/>hoặc stub mới, ghi lịch sử mới"]
```

Đây là **trạng thái Mockito quản lý**, không phải trạng thái nghiệp vụ của hệ thống.

## 2. SUT và collaborator cho ví dụ Java 17

Ta xét dịch vụ báo phí giao hàng. `DeliveryQuoteService` nhận vùng vận chuyển, hỏi `RateGateway` rồi phát báo giá qua `QuotePublisher`. Hai cổng bên ngoài được thay bằng mock; service vẫn là đối tượng thật.

Mã sản xuất, có thể đặt vào các file riêng cùng package:

```java
interface RateGateway {
    long feeFor(String zone);
}

interface QuotePublisher {
    void publish(DeliveryQuote quote);
}

record DeliveryQuote(String zone, long feeVnd) {}

final class DeliveryQuoteService {
    private final RateGateway rates;
    private final QuotePublisher publisher;

    DeliveryQuoteService(RateGateway rates, QuotePublisher publisher) {
        this.rates = rates;
        this.publisher = publisher;
    }

    DeliveryQuote quoteFor(String zone) {
        if (zone == null || zone.isBlank()) {
            throw new IllegalArgumentException("Zone is required");
        }

        long fee = rates.feeFor(zone);
        if (fee <= 0) {
            throw new IllegalStateException("Fee is unavailable");
        }

        DeliveryQuote result = new DeliveryQuote(zone, fee);
        publisher.publish(result);
        return result;
    }
}
```

Phần `rates.feeFor(...)` đại diện cho dữ liệu lấy từ ngoài, còn điều kiện “phí không hợp lệ thì không được xuất báo giá” thuộc về logic SUT cần kiểm thử. `DeliveryQuote` là Java `record`, có `equals` theo giá trị, nên test có thể so sánh trực tiếp mà không cần mock record.

Kịch bản minh họa sự khác biệt:

1. Stub `rates.feeFor("CITY")` trả `25_000L`, gọi SUT và quan sát publisher.
2. Xóa lịch sử tương tác, rồi thử gọi lại. Với `clearInvocations`, **stub còn hiệu lực**.
3. Tạo kịch bản khác với `reset`. Sau khi reset, **stub đã mất**; mock `rates` thông thường trả `0L`, nên SUT ném lỗi và không phát báo giá.

Hai kịch bản dùng **hai test riêng**, không trộn reset và clear trong một luồng kiểm thử khó theo dõi.

## 3. Test hoàn chỉnh: khác biệt được chứng minh bằng hành vi

Giả sử dự án có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Đặt `DeliveryQuoteServiceTest.java` cùng package:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DeliveryQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;

    private DeliveryQuoteService sut;

    @BeforeEach
    void setUp() {
        sut = new DeliveryQuoteService(rates, publisher);
    }

    @Test
    void clearInvocationsForgetsCallsButKeepsStubbing() {
        // Arrange: quy tắc trả lời của gateway.
        when(rates.feeFor("CITY")).thenReturn(25_000L);

        // Act lần 1: SUT gọi gateway và publisher.
        DeliveryQuote first = sut.quoteFor("CITY");
        assertEquals(new DeliveryQuote("CITY", 25_000L), first);
        verify(rates).feeFor("CITY");
        verify(publisher).publish(first);

        // Xóa lịch sử, nhưng KHÔNG xóa stubbing.
        clearInvocations(rates, publisher);
        verifyNoInteractions(rates, publisher);

        // Act lần 2: vẫn được dùng câu trả lời đã stub.
        DeliveryQuote second = sut.quoteFor("CITY");
        assertEquals(first, second);

        // Verify bây giờ chỉ thấy tương tác kể từ lúc clear.
        verify(rates).feeFor("CITY");
        verify(publisher).publish(second);
    }

    @Test
    void resetForgetsBothStubbingAndInvocationHistory() {
        // Arrange
        when(rates.feeFor("CITY")).thenReturn(25_000L);
        DeliveryQuote beforeReset = sut.quoteFor("CITY");
        assertEquals(new DeliveryQuote("CITY", 25_000L), beforeReset);

        // reset không đổi reference mà SUT đang giữ,
        // nhưng xóa lịch sử và quy tắc trả lời trên mock.
        reset(rates, publisher);
        verifyNoInteractions(rates, publisher);

        // Chưa stub lại, rates.feeFor trả 0L theo default answer.
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quoteFor("CITY"));
        assertEquals("Fee is unavailable", error.getMessage());

        // Chỉ lời gọi mới tới rates được ghi nhận.
        verify(rates).feeFor("CITY");
        verifyNoInteractions(publisher);
    }

    @Test
    void ordinaryTestNeedsNeitherClearNorReset() {
        when(rates.feeFor("CITY")).thenReturn(25_000L);

        DeliveryQuote actual = sut.quoteFor("CITY");

        assertEquals(new DeliveryQuote("CITY", 25_000L), actual);
        verify(rates).feeFor("CITY");
        verify(publisher).publish(actual);
    }

    @Test
    void invalidInputStopsBeforeAnyCollaboratorCall() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.quoteFor("   "));

        verifyNoInteractions(rates, publisher);
    }
}
```

### Phân tích ca `clearInvocations`

Ở test đầu tiên, sau lần đầu gọi SUT, Mockito đã có cả **stubbing** lẫn **hai lời gọi được ghi nhận**: `rates.feeFor("CITY")` và `publisher.publish(first)`. Dòng:

```java
clearInvocations(rates, publisher);
verifyNoInteractions(rates, publisher);
```

xác nhận rằng **lịch sử trên những mock đó đang trống ở thời điểm kiểm tra**. Nó **không chứng minh SUT chưa từng gọi chúng trước đó**; chính test đã gọi trước khi xóa. Sau đó, `rates.feeFor("CITY")` vẫn trả `25_000L` nhờ stubbing còn nguyên, và các lời gọi của lần thứ hai được ghi lại.

Việc gọi SUT hai lần trong cùng test chỉ nhằm **thấy sự khác biệt của API**. Đây không phải lời khuyên mặc định cho những nghiệp vụ có tác dụng phụ như thu tiền, gửi email hoặc ghi dữ liệu.

### Phân tích ca `reset`

Trong test thứ hai, `reset(rates, publisher)` quên cả các invocation trước đó **và** các stub. Khi SUT hỏi phí lần nữa, `rates` không còn `thenReturn(25_000L)`. Vì method trả `long`, default answer của mock thông thường là `0L` và SUT coi phí này là không hợp lệ.

**Điều không nên suy ra:** reset một gateway mock **không hủy được báo giá đã gửi ở lần gọi đầu tiên** và không phục hồi bất kỳ DB, queue hoặc API nào. Test chỉ đang quan sát lịch sử Mockito và hành vi của các lời gọi **sau** reset.

### Vì sao các test bình thường không dùng reset?

Nhờ `@ExtendWith(MockitoExtension.class)` và `@Mock`, các test độc lập có mock mới cho mỗi lần thực thi method test theo vòng đời JUnit thông thường. Ta không cần “dọn” mock sau mỗi bài test bằng `reset` hoặc `clearInvocations`. Test thứ ba và thứ tư minh họa phong cách nên ưu tiên: **Arrange – Act – Assert**, kiểm tra đúng một hành vi có ý nghĩa và không xóa lịch sử giữa chừng.

## 4. Một bảng thời gian cho cùng một mock

Giả sử mock `RateGateway rates` ban đầu chưa có lời gọi:

| Thời điểm | Thao tác | Stubbing `feeFor("CITY")` | Lịch sử `feeFor("CITY")` | Lời gọi tiếp theo trả gì? |
| --- | --- | --- | --- | --- |
| T0 | Mock mới | Không | 0 lời gọi | `0L` mặc định |
| T1 | `when(...).thenReturn(25_000L)` | Có | Chưa có lời gọi nghiệp vụ cần verify | `25_000L` |
| T2 | SUT gọi `rates.feeFor("CITY")` | Có | 1 lời gọi | `25_000L` |
| T3a | `clearInvocations(rates)` | **Có** | 0 lời gọi | `25_000L` |
| T4a | SUT gọi lại | Có | 1 lời gọi mới | `25_000L` |
| T3b | `reset(rates)` tại thời điểm T2 của **kịch bản khác** | **Không** | 0 lời gọi | `0L` |
| T4b | SUT gọi lại | Không | 1 lời gọi mới | `0L` |

Không thực hiện cả T3a lẫn T3b như một chuỗi duy nhất trong ví dụ này: đó là **hai nhánh độc lập** xuất phát từ trạng thái T2.

### Lời gọi sau khi `clearInvocations` có còn được verify không?

Có. Mockito vẫn ghi nhận các invocation **mới**. Ví dụ nếu test gọi `rates.feeFor("CITY")` hai lần trước khi clear, những lần đó không còn xuất hiện trong lịch sử; sau clear gọi một lần thì:

```java
// Giả sử đã clear và chỉ gọi feeFor("CITY") một lần sau đó.
verify(rates).feeFor("CITY"); // Khớp đúng một lần mới.
```

Không được suy từ phép verify này rằng mock **chỉ được gọi một lần trong toàn bộ test**. Với các hành vi như “không thu tiền hai lần”, việc xóa lịch sử ở giữa có thể **che mất chính lỗi bạn muốn phát hiện**.

## 5. `reset` xóa những kiểu stubbing nào?

Không chỉ `thenReturn`. Về nguyên tắc, `reset` loại bỏ cấu hình stubbing mà Mockito lưu cho mock, gồm nhiều cách định nghĩa Answer:

```java
// Các mẫu cấu hình khác nhau; đặt trong test thích hợp.
when(rates.feeFor("CITY")).thenReturn(25_000L);
when(rates.feeFor("REMOTE"))
        .thenThrow(new IllegalStateException("Rate unavailable"));

// Với method void trên một mock khác:
// doThrow(new IllegalStateException("Publish failed"))
//         .when(publisher).publish(expectedQuote);

// Với phản hồi động:
// when(rates.feeFor(anyString())).thenAnswer(invocation -> {
//     String zone = invocation.getArgument(0);
//     return zone.equals("CITY") ? 25_000L : 50_000L;
// });

// reset(rates, publisher) xóa những stub đang gắn lên các mock này.
```

Đoạn trên chỉ minh họa **những kiểu stub**; không phải phần thân của một test độc lập vì các giá trị/biến và import cần thiết có thể phụ thuộc test cụ thể.

Sau `clearInvocations(rates)`, các quy tắc `thenReturn`, `thenThrow` hoặc `thenAnswer` trên `rates` vẫn có hiệu lực. Sau `reset(rates)`, test phải **stub lại** nếu còn cần phản hồi khác mặc định.

### Một bẫy tinh tế: reset rồi stub lại không “khôi phục” lịch sử cũ

```java
reset(rates);
when(rates.feeFor("CITY")).thenReturn(25_000L);

assertEquals(25_000L, rates.feeFor("CITY"));
verify(rates).feeFor("CITY");
```

Dòng `verify` chỉ có thể thấy **lời gọi mới sau reset**. Việc stub lại không làm các interaction cũ quay trở lại. Do đó, nếu muốn kiểm tra một lời gọi trước khi reset, phải kiểm tra **trước khi xóa**; tốt hơn nữa, đừng xóa giữa bài kiểm thử trừ khi đang minh họa hoặc có một kịch bản nhiều pha thực sự cần thiết.

## 6. `reset` không reset trạng thái thật của spy

Khác với mock thông thường, một **Mockito spy** có thể thực thi logic thật ở những method chưa stub. Khi gọi `reset(spy)`, Mockito xóa stubbing và invocation history trên spy, **không khôi phục các field nghiệp vụ** đã thay đổi bởi phương thức thật.

Ví dụ Java:

```java
final class LocalCounter {
    private int value;

    int increment() {
        return ++value;
    }

    int value() {
        return value;
    }
}
```

Một test minh họa:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verifyNoInteractions;

class SpyStateTest {
    @Test
    void clearingMockitoStateDoesNotRollbackRealFields() {
        LocalCounter counterSpy = spy(new LocalCounter());

        assertEquals(1, counterSpy.increment());

        // Chỉ xóa lịch sử Mockito; field value vẫn bằng 1.
        clearInvocations(counterSpy);
        verifyNoInteractions(counterSpy);
        assertEquals(1, counterSpy.value());

        // Xóa lịch sử và stubbing Mockito; field vẫn bằng 1.
        reset(counterSpy);
        verifyNoInteractions(counterSpy);
        assertEquals(1, counterSpy.value());
    }
}
```

Ở đây, `value()` của spy là một **lời gọi được Mockito ghi nhận**. Vì vậy `verifyNoInteractions(counterSpy)` được đặt **trước** lời gọi getter sau mỗi lần clear/reset. Nếu verify không có tương tác **sau** khi gọi `counterSpy.value()`, phép verify sẽ thất bại vì chính getter đó là một interaction.

Ngoài ra, Mockito spy thường sao chép trạng thái của đối tượng được truyền vào tại thời điểm tạo; không nên mặc định mọi thay đổi trên spy cập nhật đối tượng gốc. Với field tham chiếu tới tài nguyên hoặc đối tượng mutable, cũng không thể giả định spy là deep copy an toàn.

### Spy sau reset có thể gọi method thật trở lại

Nếu bạn viết:

```java
LocalCounter counterSpy = spy(new LocalCounter());

// Stub increment để KHÔNG chạy method thật.
doReturn(99).when(counterSpy).increment();
assertEquals(99, counterSpy.increment());

reset(counterSpy);

// Stub đã mất: spy trở lại hành vi gọi method thật theo mặc định.
assertEquals(1, counterSpy.increment());
```

Đoạn này giả định đã import `doReturn`, `spy`, `reset` và `assertEquals`. **Điểm nguy hiểm:** nếu spy bọc repository, HTTP client hoặc email sender, một lời gọi sau reset có thể bất ngờ chạy **I/O thật** vì stub bảo vệ đã bị xóa. Trên spy, `clearInvocations` thường an toàn hơn nếu mục tiêu chỉ là xóa lịch sử, nhưng **giải pháp thiết kế tốt hơn vẫn là không chia sẻ spy nhiều pha khi không cần**.

## 7. Không nhầm “trạng thái bị xóa” với dữ liệu ngoài mock

Mockito không phải hệ thống transaction. `reset` và `clearInvocations` **không**:

- Khôi phục bản ghi database đã lưu, giao dịch thanh toán đã phát sinh hoặc email đã gửi.
- Xóa dữ liệu trong một `List` được Answer tùy biến cập nhật ở bên ngoài mock.
- Hoàn tác biến `AtomicInteger` hoặc bộ đếm do lambda `thenAnswer` sử dụng.
- Xóa nội dung mà một `ArgumentCaptor` **riêng biệt** đã bắt và test đang giữ.
- Khôi phục clock, biến môi trường, file hệ thống hoặc trạng thái static của ứng dụng.
- Thay đối tượng mock bằng một instance mới trong constructor đã truyền vào SUT.

Ví dụ Answer có trạng thái bên ngoài:

```java
import java.util.ArrayList;
import java.util.List;

List<String> observedZones = new ArrayList<>();

when(rates.feeFor(anyString())).thenAnswer(invocation -> {
    String zone = invocation.getArgument(0);
    observedZones.add(zone);
    return 25_000L;
});

rates.feeFor("CITY");

// Chỉ Mockito state bị reset; List ngoài mock không tự bị xóa.
reset(rates);
assertEquals(List.of("CITY"), observedZones);
```

Đây là trích đoạn trong một test đã có mock `rates` và import thích hợp. Nếu cần làm lại một phase độc lập, hãy **tạo mới các test double và dữ liệu phụ trợ** một cách rõ ràng, thay vì hy vọng một lời gọi `reset` sẽ làm sạch toàn bộ fixture.

### ArgumentCaptor và lịch sử interaction là hai nơi lưu dữ liệu khác nhau

`ArgumentCaptor` được tạo ngoài mock, rồi truyền vào `verify(...captor.capture())` để nhận đối số. Khi đã `getValue()` hoặc `getAllValues()`, dữ liệu của captor không tự được xóa bởi `reset(mock)` hoặc `clearInvocations(mock)`. Ngược lại, sau khi lịch sử trên mock bị xóa, bạn **không thể dùng một verification mới** để thu lại những invocation đã mất.

Đừng dùng captor tích lũy giá trị qua nhiều phase mà không rõ ranh giới. Trong phần lớn trường hợp, một captor cục bộ và một test độc lập dễ đọc hơn.

## 8. Vòng đời JUnit và strict stubbing: reset không phải cách “sửa” test

Trong JUnit 5, `MockitoExtension` khởi tạo các mock gắn `@Mock` và quản lý việc dùng Mockito theo vòng đời từng test. Khi test dùng mặc định **strict stubbing**, Mockito có thể cảnh báo hoặc báo lỗi nếu test cấu hình một stub nhưng không dùng đến nó, hoặc khi có mismatch đáng ngờ.

Ví dụ không nên viết:

```java
@BeforeEach
void setUp() {
    when(rates.feeFor("CITY")).thenReturn(25_000L);
    when(rates.feeFor("REMOTE")).thenReturn(80_000L);
}
```

Nếu test chỉ xử lý một vùng và không dùng stub vùng kia, `MockitoExtension` với cấu hình strict phù hợp có thể báo `UnnecessaryStubbingException`. Cách xử lý đúng không phải là đặt `reset(rates)` ở cuối test để xóa dấu vết. Hãy:

1. Chỉ stub các lời gọi thực sự cần cho **từng ca test**.
2. Giữ fixture `@BeforeEach` tập trung vào **khởi tạo SUT**, không nạp hàng loạt stub mặc định không sử dụng.
3. Nếu một stub thực sự cần dùng linh hoạt giữa nhiều nhánh do framework kiểm soát, cân nhắc `lenient()` **cục bộ** với lý do rõ ràng, thay vì nới độ nghiêm ngặt cho mọi mock.
4. Không dùng `reset` hoặc `clearInvocations` để che việc test không kiểm tra đúng hành vi.

**Quan trọng:** strictness và việc xóa lịch sử là **hai khái niệm khác nhau**. `clearInvocations` không phải chế độ `lenient`, và `reset` không phải phương pháp được khuyến nghị để giải quyết unused stubs. Đừng đặt kỳ vọng rằng xóa lịch sử sẽ thay thế được kiểm soát chất lượng test.

### Test isolation nên đến từ đâu?

Một cách tổ chức gọn:

```java
@ExtendWith(MockitoExtension.class)
class DeliveryQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;
    private DeliveryQuoteService sut;

    @BeforeEach
    void setUp() {
        sut = new DeliveryQuoteService(rates, publisher);
    }

    @Test
    void usesCityRate() {
        when(rates.feeFor("CITY")).thenReturn(25_000L);

        DeliveryQuote actual = sut.quoteFor("CITY");

        assertEquals(new DeliveryQuote("CITY", 25_000L), actual);
        verify(publisher).publish(actual);
    }
}
```

Đây là **trích đoạn mô hình tổ chức test**, lược bỏ imports vì chúng đã được liệt kê ở lớp đầy đủ phía trên. Mỗi test mới có fixture/mocks độc lập theo vòng đời JUnit thông thường. Không cần reset giữa các test, và việc không chia sẻ mutable mock giữa các test cũng tránh nhiều lỗi khi chạy song song.

## 9. Khi nào có thể dùng `clearInvocations` hoặc `reset`?

Cả hai đều là API hợp lệ. Tuy nhiên, **sử dụng ít và có mục đích**:

| Bối cảnh | Lựa chọn cân nhắc | Vì sao |
| --- | --- | --- |
| Một unit test Arrange–Act–Assert đơn giản | **Không dùng cả hai** | Mock mới theo test, verify một hành vi. |
| Cần phân tách hai phase với cùng stub và chỉ xem tương tác phase sau | `clearInvocations` có cân nhắc | Giữ phản hồi, đặt lại điểm bắt đầu đếm invocation. |
| Một test/fixture bắt buộc đổi hoàn toàn stub trên cùng mock | Có thể `reset` rồi stub lại | Xóa cả hành vi giả lẫn lịch sử; dễ gây lỗi nếu SUT tiếp tục dùng mock chưa stub. |
| Một collaborator được tạo và sử dụng trong nhiều test độc lập | **Tạo mock mới cho mỗi test** | Tránh chia sẻ lịch sử và stubbing. |
| Spy có method thật gây I/O | Tránh `reset(spy)` nếu chưa kiểm soát default behavior | Sau reset, method chưa stub có thể chạy thật. |
| Test lỗi vì `UnnecessaryStubbingException` | **Sửa stubbing dư** | Reset không phải giải pháp quản lý strictness. |
| Test cần đảm bảo một thao tác chưa từng xảy ra trong toàn bộ ca | **Không clear lịch sử trước verify** | Xóa lịch sử có thể làm phép kiểm tra âm tính sai ý nghĩa. |

Một số test harness hoặc framework kiểm thử lớn có thể quản lý mock theo phase để giảm chi phí tạo fixture. Nếu có lý do kỹ thuật thật và chấp nhận rủi ro, `clearInvocations`/`reset` vẫn hữu ích. Nhưng cách sử dụng ấy cần được tài liệu hóa vì đọc một test có xóa lịch sử giữa chừng khó hơn test độc lập.

### Chú ý test đa luồng

Nếu SUT đang gọi mock trên worker thread, trong khi test thread thực hiện `reset` hoặc `clearInvocations`, bạn có thể gặp race và kết quả verification khó dự đoán. **Không dùng hai API này đồng thời với các lời gọi hoặc verification đang hoạt động**. Trước khi kiểm tra, hãy chờ tác vụ hoàn tất bằng future/completion signal hoặc điều khiển executor một cách xác định; tránh dùng `Thread.sleep(...)` tùy ý.

Đồng thời, không nên giữ `@Mock` trong field `static` dùng chung giữa test song song. Mockito có thể phục vụ nhiều ngữ cảnh, nhưng chính **quản lý vòng đời và việc xóa trạng thái khi còn luồng hoạt động** thường gây ra flaky tests.

## 10. Phân biệt với các API nghe gần giống

| API | Tác dụng chính | Điểm khác biệt |
| --- | --- | --- |
| `verify(mock).method(...)` | Đối chiếu lời gọi đã ghi nhận | Không xóa lịch sử. |
| `verifyNoInteractions(mock)` | Assert không có lời gọi được ghi nhận | Không xóa history hay stub. |
| `verifyNoMoreInteractions(mock)` | Assert không còn invocation chưa được verify | Không xóa stubbing; không tương đương `clearInvocations`. |
| `clearInvocations(mock)` | Xóa invocation history | **Giữ stubbing**. |
| `reset(mock)` | Xóa invocation history **và** stubbing | Trở về default Answer/cấu hình gốc của mock; không reset state thực. |
| `Mockito.mock(Type.class)` | Tạo mock mới | Tạo **object khác** thay vì xóa dữ liệu trên object cũ. |
| `Mockito.spy(realObject)` | Tạo spy trên đối tượng thật | Có thể gọi method thật; xóa stubbing không khôi phục field. |

**`verifyNoMoreInteractions` không phải “không có lời gọi nào trong quá khứ”**. Nó kiểm tra còn invocation *chưa được verify* hay không. Ví dụ test đã `verify(publisher).publish(expected)` thì lời gọi đó được coi là đã xác minh. Sau `clearInvocations`, lịch sử cũ biến mất nên các phép verify tiếp theo cũng không còn nhìn thấy nó.

### Ghi chú về `MockedStatic`

`MockedStatic<T>` cũng có các thao tác quản lý riêng như `reset()` và `clearInvocations()` trong những phiên bản Mockito hỗ trợ chúng. Các thao tác ấy **không thay thế `close()`**: một phạm vi static mock vẫn phải được đóng bằng `try-with-resources` để chấm dứt việc chặn static methods. Bài này tập trung vào **mock instance** vì hai trục stubbing và invocation history thể hiện trực tiếp nhất ở đây.

## 11. Những sai lầm dễ làm test báo xanh giả

**Sai lầm 1 — Xóa lịch sử rồi khẳng định một lời gọi chưa từng xảy ra.**

```java
sut.quoteFor("CITY");
clearInvocations(rates, publisher);

// Phép kiểm tra có thể pass, nhưng SUT đã gọi cả hai trước đó.
verifyNoInteractions(rates, publisher);
```

Nếu hợp đồng là “không được gọi publisher khi lỗi”, hãy tạo tình huống lỗi và **verify trước khi xóa**; tốt nhất không clear.

**Sai lầm 2 — Reset để tránh phải xử lý stubbing sai.**

```java
when(rates.feeFor("CITY")).thenReturn(25_000L);
reset(rates); // Mọi stubbing vừa tạo đã bị bỏ.
sut.quoteFor("CITY"); // Có thể ném lỗi do mặc định trả 0L.
```

Lệnh reset ở đây triệt tiêu chính Arrange của test. Nếu có thể viết lại setup, bỏ reset và chỉ cấu hình phản hồi cần thiết.

**Sai lầm 3 — Reset spy rồi bất ngờ gọi logic thật.**

```java
// Giả sử spyRepository đã được stub để không chạm DB.
// reset(spyRepository);
// spyRepository.save(entity); // Có thể chạy method thật và ghi DB!
```

Giải pháp tốt hơn là mock repository interface hoặc dùng fake phù hợp, không chia sẻ spy có I/O giữa nhiều phase.

**Sai lầm 4 — Reset mock nhưng mong SUT đã được tạo lại.**

```java
RateGateway rates = mock(RateGateway.class);
DeliveryQuoteService sut =
        new DeliveryQuoteService(rates, mock(QuotePublisher.class));

reset(rates); // Vẫn là cùng RateGateway được sut giữ.
```

Nếu SUT có trạng thái nội bộ cần khởi tạo lại, `reset(rates)` **không làm điều đó**. Tạo SUT và mock mới, hoặc thiết kế API reset trạng thái nghiệp vụ riêng nếu thật sự có hợp đồng ấy.

**Sai lầm 5 — Đếm mọi lời gọi sau mỗi phase vì muốn test “chặt”.**

Chia test thành nhiều phase và gọi `clearInvocations` chỉ để `verify(helper, times(1))` ở từng phase có thể khiến test phụ thuộc cách thực thi helper. Hãy đặt trọng tâm vào **kết quả, ngoại lệ và tác dụng phụ có ý nghĩa**. Số lần gọi chỉ cần verify khi thuộc hợp đồng như không charge hai lần hoặc không phát sự kiện trùng.

## 12. Bài tập tự kiểm tra

**Bài 1.** Mock `rates` đã được stub trả `25_000L` và SUT gọi `feeFor("CITY")` một lần. Sau `clearInvocations(rates)`, lời gọi kế tiếp trả gì?

**Đáp án:** Vẫn `25_000L` vì stubbing được giữ. Nhưng lời gọi cũ không còn trong lịch sử để `verify`.

**Bài 2.** Cùng kịch bản, sau `reset(rates)` và không stub lại, lời gọi `feeFor("CITY")` trả gì trên một mock thông thường?

**Đáp án:** Với method trả `long`, default answer thường là `0L`. Lịch sử cũ cũng đã bị xóa.

**Bài 3.** Test gọi publisher một lần rồi `clearInvocations(publisher)` và `verifyNoInteractions(publisher)` pass. Có chứng minh không từng phát sự kiện không?

**Đáp án:** Không. Lệnh clear đã xóa bằng chứng về lời gọi trước đó. Muốn bảo vệ hợp đồng “không được phát”, không xóa lịch sử trước khi verify.

**Bài 4.** Test đã stub `thenThrow` cho gateway. Muốn quên các tương tác cũ nhưng lần gọi sau vẫn phải ném lỗi, dùng lệnh nào?

**Đáp án:** `clearInvocations(gateway)`. `reset(gateway)` sẽ loại bỏ stubbing ném lỗi đó.

**Bài 5.** Một spy thực hiện `counter.increment()` rồi `reset(counterSpy)`. Trường `value` đã tăng có về 0 không?

**Đáp án:** Không. `reset` xóa trạng thái Mockito quản lý, không hoàn tác field của đối tượng thật/spy.

**Bài 6.** Với `MockitoExtension`, có cần `@AfterEach void tearDown() { reset(rates); }` để tránh test sau bị ảnh hưởng không?

**Đáp án:** Thông thường không. Mock được tạo theo vòng đời của mỗi test, và test độc lập là cách tốt hơn so với dọn mock thủ công sau mỗi ca.

**Bài 7.** Strict stubbing báo `UnnecessaryStubbingException` vì có ba stub nhưng chỉ một được dùng. Nên gọi `reset` cuối test không?

**Đáp án:** Không. Chuyển stub vào các test cần nó, bỏ setup dư, hoặc cân nhắc `lenient()` cục bộ khi thực sự có lý do.

**Bài 8.** Một `ArgumentCaptor` đã giữ `Receipt` từ `verify(publisher).publish(captor.capture())`. Sau `reset(publisher)`, giá trị trong captor có tự biến mất không?

**Đáp án:** Không. Captor là đối tượng riêng đã giữ giá trị. Ngược lại, Mockito sẽ không thể verify lại invocation bị xóa trên mock.

**Bài 9.** SUT chạy bất đồng bộ, worker vẫn đang gọi mock. Có nên `clearInvocations` ngay sau khi scheduling xong để chờ phase hai không?

**Đáp án:** Không. Cần đợi tác vụ hoàn tất và xác định ranh giới phase; xóa tương tác khi còn lời gọi đang diễn ra có thể tạo race và test không ổn định.

**Bài 10.** Khi nào `reset` thật sự có thể hợp lý?

**Gợi ý:** Khi test harness có nhiều giai đoạn và **cố ý** muốn bỏ toàn bộ stubbing và invocation history trên cùng mock để cấu hình lại, với ranh giới được kiểm soát. Với unit test thông thường, tạo mock mới dễ đọc hơn.

## Ghi nhớ

**`clearInvocations(mock)` xóa lịch sử lời gọi nhưng giữ stubbing; `reset(mock)` xóa cả lịch sử lời gọi lẫn stubbing.** Cả hai vẫn giữ cùng mock instance, không hoàn tác trạng thái thật, không xóa dữ liệu ngoài mock và không thay thế việc quản lý vòng đời test. Trong Java/JUnit 5 với Mockito, hãy ưu tiên **mock mới cho mỗi test**, chỉ stub những gì cần thiết và kiểm tra **tương tác nghiệp vụ có ý nghĩa**. Dùng hai API xóa trạng thái có chủ đích, bởi một lịch sử đã xóa không còn giúp chứng minh điều gì thực sự xảy ra trước đó.
