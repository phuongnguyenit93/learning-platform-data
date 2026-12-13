# Phương thức `final`, lớp `final` và khả năng của `MockMaker`

## Mục tiêu học tập

Khi viết unit test Java với Mockito, bạn có thể gặp một phụ thuộc nằm trong SDK bên thứ ba được khai báo `final class`, hoặc một phương thức được đánh dấu `final`. Nếu chỉ nhớ rằng “Mockito tạo lớp con để làm mock”, bạn sẽ kết luận không thể mock các kiểu đó. Kết luận ấy **phụ thuộc vào `MockMaker` đang được sử dụng**: Mockito hiện đại có cơ chế *inline mock maker* có thể mock nhiều lớp và phương thức `final`, trong khi cơ chế dựa trên lớp con có các giới hạn khác.

Trong chương **Đặc điểm kiểu Java** của module thực hành test double và Mockito, bài học này giúp bạn:

- Hiểu chính xác `final` của Java hạn chế **kế thừa và override** như thế nào.
- Phân biệt `SUBCLASS`, `INLINE` và `PROXY` ở mức năng lực của các `MockMaker` trong Mockito.
- Biết vì sao **Mockito 5 trên JVM thông thường** thường mock được `final class` và `final method` mà không phải sửa mã production.
- Viết test JUnit 5 sử dụng `@Mock`, stubbing và `verify` trên một phụ thuộc `final`.
- Nhận biết các tình huống môi trường, cấu hình hoặc phương thức đặc biệt vẫn khiến việc mock thất bại.
- Biết khi nào nên **mock phụ thuộc final trực tiếp**, khi nào nên tạo **adapter/interface** để test dễ hiểu và ít phụ thuộc vào cơ chế Mockito.

## 1. Từ khóa `final` thực sự cấm điều gì?

Trong Java, `final` có nhiều ngữ nghĩa tùy vị trí:

| Khai báo | Tác dụng trong Java | Liên hệ tới test |
|---|---|---|
| `final class` | Không thể khai báo lớp con bằng `extends` | Mock maker tạo subclass không thể tạo lớp con của kiểu này |
| `final` trên instance method | Lớp con không thể **override** phương thức đó | Mock maker dựa trên override không chặn được lời gọi phương thức ấy |
| `final` trên biến/tham số | Không được gán lại biến/tham số sau khi khởi tạo thích hợp | **Không** có nghĩa object được tham chiếu là bất biến hoặc không thể mock |
| `static final` trên hằng | Không thể gán lại trường sau khởi tạo, thường dùng cho hằng số | Không đồng nghĩa với instance method `final`; vấn đề mock static là chủ đề khác |

Ví dụ:

```java
final class ClosedClient {
    String load(String id) {
        return "REAL-" + id;
    }
}

class OpenClient {
    final String load(String id) {
        return "REAL-" + id;
    }
}

// Không hợp lệ: ClosedClient không cho kế thừa.
// class Child extends ClosedClient {}

// Không hợp lệ: load(...) ở OpenClient là final.
// class Child extends OpenClient {
//     @Override String load(String id) { return "TEST"; }
// }
```

Đây là **quy tắc ngôn ngữ Java**. Mockito không biến câu lệnh `extends ClosedClient` thành hợp lệ, cũng không làm Java cho phép source code override phương thức `final`. Thay vào đó, một số `MockMaker` dùng kỹ thuật khác để xử lý lời gọi tại runtime.

> Đừng nhầm `final` với `private`: phương thức `private` không thể được override và không phải điểm mở rộng để Mockito stub trực tiếp theo cách thông thường. Mock được một `final` method **không có nghĩa** có thể mock mọi `private` method.

## 2. `MockMaker` nằm ở đâu trong Mockito?

`MockMaker` là một **điểm mở rộng nội bộ công khai qua SPI** của Mockito, chịu trách nhiệm tạo mock và hỗ trợ chặn, quan sát lời gọi. Cách hiện thực hóa mock khác nhau theo engine.

```mermaid
flowchart TD
    T["JUnit 5 test: mock(Client.class) / @Mock"] --> M["Mockito"]
    M --> C{"MockMaker được chọn"}
    C --> S["SUBCLASS: tạo subclass / override"]
    C --> I["INLINE: instrumentation, can thiệp bytecode lúc chạy"]
    C --> P["PROXY: Java dynamic proxy cho interface"]
    S --> L["Giới hạn với final class / final method"]
    I --> F["Có thể hỗ trợ nhiều final class / final method"]
    P --> A["Chỉ phù hợp interface, không phải class final"]
```

Các `MockMaker` thường được nhắc đến:

| `MockMaker` | Cách tiếp cận | Khả năng với `final` |
|---|---|---|
| **SUBCLASS** | Sinh lớp con và override phương thức có thể ghi đè | **Không** mock trực tiếp `final class`; không stub/verify được `final method` như phương thức override thông thường |
| **INLINE** | Dùng khả năng instrumentation trên JVM để chặn lời gọi khi chạy | **Có thể** mock nhiều `final class` và `final method`; còn tùy JVM, bytecode, loại phương thức và cấu hình |
| **PROXY** | Dựa trên proxy của Java cho interface | Dùng cho interface, **không** tạo mock của một concrete `final class` |

### Điều quan trọng về phiên bản

- Với các phiên bản Mockito cũ, mock maker dựa trên subclass từng là lựa chọn thông dụng; hỗ trợ `final` cần bật inline mock maker.
- **Từ Mockito 5**, `INLINE` là mock maker mặc định của Mockito trên các JVM Java thông thường. Vì vậy, nhiều trường hợp `@Mock SomeFinalClass` hoạt động ngay khi dự án dùng bộ phụ thuộc Mockito hiện đại và môi trường hỗ trợ instrumentation.
- Việc dự án **đang sử dụng `MockMaker` nào** không thể suy ra chỉ từ cú pháp `@Mock`. Hãy xét phiên bản, cấu hình plugin, runtime và những phụ thuộc test có thể chọn mock maker khác.

Ví dụ được viết cho **Java 17+, JUnit Jupiter và Mockito 5 trên JVM hỗ trợ inline mocking**. Nội dung này không giả định rằng mọi môi trường (Android, native image, sandbox JVM đặc biệt...) có khả năng instrumentation giống nhau.

## 3. Ví dụ `final class` có `final method`: mock được khi dùng INLINE

Giả sử SDK vận chuyển cung cấp một client không thể kế thừa:

```java
final class RemoteShippingClient {
    final long feeFor(String zone) {
        // Giả lập code không được phép chạy trong unit test.
        throw new IllegalStateException("Real remote shipping must not run");
    }
}
```

Service tính tổng chi phí bằng cách gọi client đó:

```java
import java.util.Objects;

final class ShippingQuoteService {
    private final RemoteShippingClient remote;

    ShippingQuoteService(RemoteShippingClient remote) {
        this.remote = Objects.requireNonNull(remote);
    }

    long total(String zone, long subtotal) {
        if (zone == null || zone.isBlank() || subtotal < 0) {
            throw new IllegalArgumentException("Invalid shipping request");
        }
        long shippingFee = remote.feeFor(zone);
        return Math.addExact(subtotal, shippingFee);
    }
}
```

**Unit test bằng JUnit 5 và Mockito:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RemoteShippingClient remote;

    @Test
    void usesStubbedFinalMethodToCalculateQuote() {
        // Given: một mock của final class và final method.
        when(remote.feeFor("REMOTE")).thenReturn(15_000L);
        ShippingQuoteService service = new ShippingQuoteService(remote);

        // When: SUT thật chạy logic nghiệp vụ.
        long total = service.total("REMOTE", 100_000L);

        // Then: kết quả và lời gọi ở ranh giới.
        assertEquals(115_000L, total);
        verify(remote).feeFor("REMOTE");
    }

    @Test
    void rejectsInvalidRequestBeforeCallingRemoteClient() {
        ShippingQuoteService service = new ShippingQuoteService(remote);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.total(" ", 100_000L)
        );
        verifyNoInteractions(remote);
    }
}
```

Ở môi trường inline mock maker hỗ trợ kiểu này, lệnh `when(remote.feeFor(...))` **không chạy implementation thật**, nên ngoại lệ `"Real remote shipping must not run"` không xuất hiện. Mockito trả phản hồi được stub và ghi nhận lời gọi để `verify`.

Ngược lại, khi dùng mock maker chỉ tạo subclass, Mockito không thể tạo mock của `RemoteShippingClient` vì class là `final`. Với một **class không final nhưng phương thức final**, subclass mock maker có thể tạo object mock cho class song vẫn **không thể chặn phương thức final** một cách đáng tin cậy qua cơ chế override. Điều đó có thể khiến code thật được gọi ngoài ý muốn.

**Điểm cần nhớ:** test phải gọi `ShippingQuoteService` **thật**. Nếu mock luôn cả `ShippingQuoteService`, bạn sẽ không còn kiểm tra công thức tính tổng. `remote` là phụ thuộc cần cô lập; `ShippingQuoteService` mới là SUT.

## 4. Phương thức `final` trong lớp không `final`

Không cần toàn bộ class là `final` mới gặp hạn chế. Hãy xem:

```java
class LegacyRateProvider {
    final int baseRatePercent() {
        return 10;
    }

    int totalWithRate(int amount) {
        return amount + amount * baseRatePercent() / 100;
    }
}
```

Nếu muốn thử **giữ logic `totalWithRate(...)` thật** nhưng thay kết quả của `baseRatePercent()`, có thể dùng Mockito spy khi inline mock maker hỗ trợ intercept phương thức final:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

import org.junit.jupiter.api.Test;

class LegacyRateProviderTest {
    @Test
    void stubsFinalMethodOnSpyWhenInlineMockingIsSupported() {
        LegacyRateProvider provider = spy(new LegacyRateProvider());
        doReturn(20).when(provider).baseRatePercent();

        assertEquals(120, provider.totalWithRate(100));
    }
}
```

**Vì sao dùng `doReturn(...).when(spy)...`?** `when(spy.baseRatePercent()).thenReturn(20)` có thể **gọi phương thức thật ngay trong giai đoạn thiết lập stub**. Với mã kế thừa có I/O hoặc ném ngoại lệ, đó có thể là side effect không mong muốn. `doReturn` tránh lời gọi thật khi stub, còn những phương thức khác chưa stub của spy vẫn có thể chạy thật.

Spy chỉ là một giải pháp khi thật sự cần **partial mocking**, ví dụ bảo trì legacy code. Đối với thiết kế mới, tách việc lấy tỷ lệ thành một interface rồi inject vào calculator thường đem lại test đơn giản và ổn định hơn.

## 5. Vì sao có dự án mock `final` được, dự án khác lại không?

Một bài test đang chạy trên Mockito cũ, một JVM không hỗ trợ attach/instrumentation, hoặc mock maker khác có thể báo lỗi như:

```text
Cannot mock/spy class ... (final class)
```

Hoặc một lỗi khởi tạo liên quan **inline Byte Buddy mock maker** / instrumentation. Hai loại lỗi không nhất thiết cùng nguyên nhân:

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
|---|---|---|
| Báo không thể mock vì class final | Đang dùng `SUBCLASS`, Mockito cũ hoặc cấu hình mock maker khác | Xác nhận phiên bản và mock maker; cân nhắc `INLINE` nếu môi trường cho phép |
| Inline mock maker không khởi tạo được | JVM thiếu hoặc hạn chế cơ chế instrumentation/agent | Kiểm tra môi trường Java và hướng dẫn thiết lập agent của phiên bản Mockito đang dùng |
| Test hoạt động trên desktop JVM nhưng lỗi trên Android | Khả năng mock maker/runtime khác nhau | Dùng test double qua interface/adapter; chọn framework hỗ trợ đúng nền tảng |
| Mock được final class nhưng không mock được một phương thức đặc biệt | Giới hạn đối với `native`, `private` hoặc loại phương thức khác | Thiết kế seam ở mức API công khai phù hợp; không coi mọi phương thức đều có thể mock |
| Mock chạy nhưng trả `0`/`null` không như kỳ vọng | Chưa stub đúng phương thức/overload hoặc đối số | Kiểm tra stubbing, argument matcher, assertion và `verify` |

### Mock maker và cấu hình plugin

Mockito hỗ trợ cơ chế chọn plugin thông qua resource có tên:

```text
mockito-extensions/org.mockito.plugins.MockMaker
```

Ở những cấu hình có hỗ trợ, nội dung resource này có thể chọn ví dụ:

```text
mock-maker-inline
```

hoặc:

```text
mock-maker-subclass
```

Đây là **ví dụ định danh cấu hình**, không phải yêu cầu bạn tạo resource trong mọi dự án. Trên **Mockito 5/JVM thông thường**, inline đã là mặc định nên thường không cần thêm cấu hình để bật lại. Nếu gặp lỗi, đừng tạo nhiều resource chồng chéo hoặc sao chép hướng dẫn cũ về artifact `mockito-inline` mà chưa kiểm tra phiên bản hiện dùng.

Một số phiên bản Mockito còn cho phép chọn `MockMaker` cho một mock thông qua `MockSettings`; việc cấu hình này hữu ích khi kiểm tra tính tương thích, nhưng **không biến khả năng của SUBCLASS thành INLINE**. Hãy xem tài liệu của phiên bản dự án trước khi sử dụng API cấu hình chuyên biệt.

### Vấn đề agent trên các JDK mới

INLINE dựa vào khả năng instrumentation, thường thông qua Java agent/Byte Buddy. Trên một số JDK mới, **dynamic agent attachment** có thể phát cảnh báo hoặc chịu hạn chế cấu hình; vì vậy cách khởi tạo inline mock maker có thể cần điều chỉnh cách cấp agent theo hướng dẫn hiện hành của Mockito và JVM.

Không nên sửa mã production để xóa `final` chỉ vì test gặp lỗi môi trường. Trước hết hãy xác định **mock maker**, JDK và cách test runner khởi động JVM. Việc thay đổi JVM flags, test dependencies hoặc môi trường CI là lựa chọn kỹ thuật của dự án, không phải phần tất yếu của `@Mock`.

## 6. `final` không có nghĩa mock mọi thứ là ý tưởng hay

Khả năng mock một kiểu không đồng nghĩa kiểu đó **nên** được mock.

```java
record Money(long cents, String currency) {}
```

`record` là một dạng class **final** theo thiết kế. Mockito inline có thể hỗ trợ mock các kiểu final thích hợp, nhưng `Money` là **đối tượng giá trị (value object)**: thay vì viết `@Mock Money money`, hãy tạo một giá trị thật:

```java
Money amount = new Money(100_000L, "VND");
```

Lợi ích: test sử dụng đúng `equals`, accessor, validation và các bất biến của đối tượng giá trị; không phải stub mọi accessor theo cách dễ sai. Một mock `Money` chưa stub có thể trả `0` hoặc `null`, dẫn đến test xanh hoặc đỏ vì lý do không liên quan mục tiêu.

| Kiểu cần dùng | Lựa chọn thường hợp lý | Vì sao? |
|---|---|---|
| Final SDK client gọi mạng/hệ thống ngoài | `@Mock` nếu inline hỗ trợ, hoặc mock interface adapter | Cô lập side effect |
| Record / value object `Money`, `OrderId` | **Đối tượng thật** | Dữ liệu ổn định, không cần mô phỏng hành vi |
| Final domain service chứa logic cần kiểm tra | **Đối tượng thật** | Đây thường là SUT; mock nó sẽ bỏ qua logic |
| Final utility có hàm thuần | **Gọi hàm thật** | Assertion đầu ra rõ ràng hơn verification |
| Legacy class không tách phụ thuộc | `@Spy` có chủ đích, nếu cần và môi trường hỗ trợ | Giữ một phần logic thật; nên cải thiện thiết kế về lâu dài |

Những phương thức `static`, constructor, `equals`/`hashCode`, `native` hay đặc thù bytecode có **quy tắc và giới hạn riêng**; việc mock được một instance method `final` không tự động suy ra mọi cơ chế mocking nâng cao đều có thể áp dụng. Trong module unit test, ưu tiên ranh giới phụ thuộc dễ hiểu thay vì cố chặn mọi đoạn mã.

## 7. Lựa chọn thiết kế khác: adapter/interface thay vì mock final client

Nếu code dùng một SDK `final` và bạn muốn test ít phụ thuộc vào Byte Buddy, có thể đặt một **interface do ứng dụng sở hữu** ở ranh giới.

```java
interface ShippingRates {
    long feeFor(String zone);
}

final class RemoteShippingAdapter implements ShippingRates {
    private final RemoteShippingClient client;

    RemoteShippingAdapter(RemoteShippingClient client) {
        this.client = client;
    }

    @Override
    public long feeFor(String zone) {
        return client.feeFor(zone);
    }
}
```

Service nhận interface:

```java
final class PortableShippingQuoteService {
    private final ShippingRates rates;

    PortableShippingQuoteService(ShippingRates rates) {
        this.rates = rates;
    }

    long total(String zone, long subtotal) {
        if (zone == null || zone.isBlank() || subtotal < 0) {
            throw new IllegalArgumentException("Invalid shipping request");
        }
        return Math.addExact(subtotal, rates.feeFor(zone));
    }
}
```

Unit test chỉ cần mock interface `ShippingRates`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class PortableShippingQuoteServiceTest {
    @Test
    void calculatesQuoteWithoutMockingFinalSdkClass() {
        ShippingRates rates = mock(ShippingRates.class);
        when(rates.feeFor("REMOTE")).thenReturn(15_000L);
        PortableShippingQuoteService service =
            new PortableShippingQuoteService(rates);

        assertEquals(115_000L, service.total("REMOTE", 100_000L));
        verify(rates).feeFor("REMOTE");
    }
}
```

**Trade-off:** cách dùng adapter tạo thêm interface/lớp và yêu cầu wiring trong production, nhưng đổi lại SUT không phải phụ thuộc trực tiếp vào kiểu cuối cùng của SDK. Test ở tầng service cũng không cần mock class `final`, giúp dễ di chuyển giữa các nền tảng.

Adapter không tự chứng minh client SDK hoạt động đúng: nên có kiểm thử riêng cho `RemoteShippingAdapter`, ví dụ contract/integration test phù hợp với SDK thật hoặc môi trường thử nghiệm. Chỉ thêm abstraction khi nó tạo một **ranh giới nghiệp vụ/kỹ thuật có ý nghĩa**, không phải máy móc bọc mọi `final class`.

## 8. Một số ngộ nhận thường gặp

**“Mockito hoàn toàn không mock được `final`.”** Sai trong nhiều cấu hình hiện đại. Inline mock maker cho phép mock nhiều lớp/phương thức final.

**“Cứ dùng Mockito 5 là mọi `final class` trên mọi JVM đều mock được.”** Không chính xác. Năng lực còn tùy cấu hình mock maker, JVM/agent, platform và loại thành phần được mock.

**“Mock final class nghĩa là thực thi logic thật rồi ghi nhận kết quả.”** Không. **Mock** thông thường bỏ qua logic thật cho phương thức chưa được cấu hình và trả giá trị mặc định; **spy** mới chạy hành vi thật theo mặc định.

**“Nếu mock final được thì nên mock chính SUT.”** Không. Nếu SUT chứa công thức cần kiểm tra, hãy chạy SUT thật và mock các phụ thuộc tạo side effect.

**“Bỏ `final` ở production là cách sửa tốt nhất khi test lỗi.”** Chưa chắc. Trước hết cần kiểm tra môi trường, mock maker và khả năng dùng interface/adapter.

**“Verify tất cả phương thức final là test tốt.”** `verify` chỉ chứng minh tương tác. Nên bảo vệ **kết quả nghiệp vụ** trước, rồi verify đúng những tương tác thuộc hợp đồng; nếu không, test dễ vỡ khi refactor.

## 9. Quy trình chẩn đoán thực tế

Khi unit test gặp khó khăn với một kiểu final, thực hiện theo thứ tự:

1. **Xác định đúng đối tượng đang mock.** Đây là phụ thuộc I/O cần cô lập, hay là SUT/value object đáng lẽ phải dùng thật?
2. **Đọc chữ ký Java.** Là `final class`, instance method `final`, `static`, `native` hay `private`? Các trường hợp khác nhau không có chung giải pháp.
3. **Xác định phiên bản Mockito và mock maker đang hoạt động.** Đặc biệt chú ý `SUBCLASS` so với `INLINE`.
4. **Kiểm tra nền tảng chạy test.** JVM desktop/server, Android, native image và các chính sách agent có thể khác nhau.
5. **Tạo phép thử cô lập một phụ thuộc nhỏ.** Stub một phương thức công khai có kết quả rõ ràng; nếu không hoạt động, đọc nguyên nhân gốc trong exception thay vì sửa SUT.
6. **Chọn cách thiết kế có chi phí phù hợp.** Dùng inline để mock client trực tiếp nếu hợp lệ, hoặc bọc qua interface/adapter nếu cần tính di động và tách phụ thuộc.
7. **Sau khi mock được, kiểm tra đúng nghiệp vụ.** Stubbing là bước chuẩn bị; assertion và verification có chọn lọc mới đánh giá hành vi của SUT.

Một cách thử test có thực sự bảo vệ công thức là tạm thay `return Math.addExact(subtotal, shippingFee)` bằng `return subtotal;`. Test `usesStubbedFinalMethodToCalculateQuote` phải FAIL vì mong `115_000L` mà nhận `100_000L`. Sau đó khôi phục mã đúng. Đây là phép thử chất lượng **assertion**, không phải phép kiểm tra phiên bản `MockMaker`.

## 10. Tự kiểm tra kiến thức

**Câu 1.** Lớp `final class RemoteShippingClient` có thể bị `class Child extends RemoteShippingClient` kế thừa không?

**Đáp án:** Không. Java cấm kế thừa final class ở source code; khả năng mock bằng INLINE không thay đổi quy tắc `extends` đó.

**Câu 2.** Vì sao `SUBCLASS` không xử lý được `final method` như những phương thức thông thường?

**Đáp án:** Vì Java cấm override final method. SUBCLASS dựa vào tạo lớp con/override, còn INLINE dùng instrumentation để chặn lời gọi trong những trường hợp được hỗ trợ.

**Câu 3.** Mockito 5 trên JVM thông thường thường dùng mock maker mặc định nào?

**Đáp án:** INLINE. Nhưng vẫn cần chú ý plugin/cấu hình, JVM và các ràng buộc runtime cụ thể.

**Câu 4.** Test `@Mock RemoteShippingClient remote` chạy được; điều đó chứng minh client thật đã gọi mạng thành công chưa?

**Đáp án:** Chưa. Mockito chỉ mô phỏng kết quả và ghi nhận tương tác. Cần kiểm thử tích hợp adapter/client riêng để kiểm chứng I/O thật.

**Câu 5.** Nên tạo `@Mock Money money` cho một record giá trị thuần vì record cũng là final?

**Đáp án:** Thường không. Nên tạo `new Money(...)` thật vì nó là dữ liệu; mock chưa stub có thể trả mặc định và che lỗi.

**Câu 6.** Khi nào interface/adapter có lợi hơn mock trực tiếp final SDK client?

**Đáp án:** Khi dự án cần dễ thay SDK, muốn tách ranh giới rõ ràng, chạy nhiều môi trường mock maker khác nhau hoặc cần tránh gắn unit test với cơ chế instrumentation. Adapter có thêm chi phí code, nên cần lý do thiết kế cụ thể.

### Ghi nhớ

- `final class` ngăn **kế thừa**; `final method` ngăn **override**, nhưng không phủ định mọi khả năng mock tại runtime.
- `SUBCLASS` bị giới hạn bởi `final`; `INLINE` của Mockito hiện đại có thể mock nhiều final class/method trên JVM hỗ trợ instrumentation.
- **Mockito 5** thường dùng inline mặc định; các môi trường, plugin và JDK vẫn có thể tạo giới hạn hoặc yêu cầu cấu hình khác.
- Dù mock được class final, hãy **giữ SUT thật**, stub phụ thuộc bên ngoài và assert kết quả nghiệp vụ.
- `@Spy` chạy logic thật theo mặc định; khi stub spy, cân nhắc `doReturn(...).when(spy)...` để tránh gọi mã thật trong bước setup.
- Mock value object là không cần thiết trong nhiều trường hợp; interface/adapter là lựa chọn hữu ích khi muốn giảm phụ thuộc vào SDK final.
- Mục tiêu không phải “mock được mọi thứ”, mà là **test có ý nghĩa, xác định và không dễ vỡ khi refactor**.
