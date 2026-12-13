# `STRICT_STUBS` và mục đích phát hiện cấu hình thừa hoặc sai

Trong một unit test Java sử dụng Mockito, việc khai báo `when(mock.method(...)).thenReturn(...)` không chỉ giúp dependency trả dữ liệu giả lập. Mỗi stub còn mô tả một **kịch bản mà người viết test tin rằng mã đang kiểm thử sẽ sử dụng**. Nếu kịch bản đó không xảy ra, nguyên nhân có thể là test thiết lập thừa, sai tham số, sai nhánh nghiệp vụ hoặc mã sản xuất đã thay đổi.

`Strictness.STRICT_STUBS` là chế độ kiểm tra *cách sử dụng stub* của Mockito. Nó giúp phát hiện sớm những cấu hình không có tác dụng hoặc không khớp với lời gọi thực tế, thay vì để test âm thầm nhận giá trị mặc định của mock rồi thất bại ở một vị trí khó hiểu hơn. Đây là một công cụ **nâng chất lượng phản hồi của test**, không phải cam kết rằng mọi logic nghiệp vụ đều được kiểm thử đúng.

Bài học thuộc chương **Vòng đời và độ nghiêm ngặt** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành với Java, JUnit 5 và Mockito; hiểu `UnnecessaryStubbingException` và `PotentialStubbingProblem`, biết cấu hình strictness ở đúng vòng đời test, cân nhắc `lenient()`, và tiếp tục áp dụng nguyên tắc chỉ verify những tương tác thực sự thuộc hợp đồng nghiệp vụ. Những khái niệm mock, stub, spy, fake, argument matcher, `verify` và `ArgumentCaptor` đều có liên hệ trực tiếp với việc thiết kế test gọn, cô lập dependency mà không dễ vỡ khi refactor.

## 1. Strict stubbing kiểm tra điều gì?

Hãy hình dung một test tạo ba stub:

```java
when(repository.findById("O-1")).thenReturn(Optional.of(order1));
when(repository.findById("O-2")).thenReturn(Optional.of(order2));
when(exchangeRate.rate("VND")).thenReturn(1.0);
```

Giả sử mã đang kiểm thử chỉ gọi `repository.findById("O-1")` và không gọi hai stub còn lại. Có ít nhất hai khả năng:

- **Thiết lập thừa:** người viết test copy một fixture chung nhưng kịch bản này không cần `O-2` hay exchange rate.
- **Sai kỳ vọng:** mã đáng ra phải tra `O-2` hoặc tỷ giá nhưng đi theo nhánh khác; có thể test hoặc implementation bị sai.

Chế độ `STRICT_STUBS` được thiết kế để làm những tình huống đó **hiện ra thay vì bị bỏ qua**.

Ba lợi ích thường được nhắc đến:

1. **Phát hiện stub không được dùng**: báo cấu hình đã khai báo nhưng không có lời gọi thực tế sử dụng, thường bằng `UnnecessaryStubbingException` khi hoàn tất phiên kiểm thử.
2. **Phát hiện khả năng sai đối số**: nếu một method đã stub với đối số này nhưng mã sản xuất gọi cùng method với đối số khác, Mockito có thể báo sớm `PotentialStubbingProblem`.
3. **Hỗ trợ verification gọn hơn**: khi dùng `verifyNoMoreInteractions(...)`, các lời gọi **đã khớp stub** có thể được coi là đã xác minh trong chế độ `STRICT_STUBS`, giảm nhu cầu verify lại tương tác chỉ để phục vụ cơ chế “không còn lời gọi nào khác”.

Điểm quan trọng: **strict stubbing không đồng nghĩa “cấm mọi lời gọi chưa stub”**. Một mock vẫn có thể nhận lời gọi chưa stub và trả câu trả lời mặc định. `STRICT_STUBS` tập trung vào sự **nhất quán giữa những gì đã stub và những gì thực sự được gọi**, chứ không biến mock thành một danh sách method được phép duy nhất.

| Hiện tượng | `STRICT_STUBS` giúp gì? | Không tự chứng minh được gì? |
| --- | --- | --- |
| Stub được tạo nhưng không dùng | Có thể báo stub thừa khi kết thúc test | Không biết stub thừa do test hay mã nghiệp vụ sai |
| Method được stub với `"O-1"` nhưng SUT gọi `"O-9"` | Có thể báo nghi vấn mismatch sớm | Không kết luận ngay giá trị nào mới đúng theo domain |
| SUT gọi một method chưa từng được stub | Vẫn có thể trả default answer | Không tự động thất bại chỉ vì method đó chưa stub |
| Stub đã dùng, sau đó test gọi `verifyNoMoreInteractions` | Tránh verify lại lời gọi chỉ để đánh dấu stub | Không cho phép tùy tiện bỏ qua mọi lời gọi khác |
| Service trả một kết quả sai | Cần assertion nghiệp vụ phát hiện | Strictness không thay assertion |

## 2. Ba mức `Strictness` thường gặp

Mockito cung cấp enum `org.mockito.quality.Strictness` với ba mức được sử dụng phổ biến:

| Mức | Hành vi chính | Khi cân nhắc |
| --- | --- | --- |
| `STRICT_STUBS` | Kiểm tra stub thừa, cảnh báo lỗi sớm ở một số tình huống sai đối số; hỗ trợ auto-verification cho stubbed invocations | **Nên ưu tiên** cho unit test Mockito mới |
| `WARN` | Phát các gợi ý/chẩn đoán về stubbing không hợp lệ ra nơi báo cáo phù hợp, thay vì xử lý nghiêm như `STRICT_STUBS` | Hệ thống cũ đang chuyển dần sang strict |
| `LENIENT` | Không áp dụng các kiểm tra strict-stubbing tương ứng cho các stub thuộc phạm vi đó | Trường hợp ngoại lệ có lý do rõ ràng, không phải mặc định |

`WARN` không có nghĩa test sẽ thất bại vì mọi vấn đề được cảnh báo. Đừng dựa vào việc một dòng cảnh báo console sẽ được người khác đọc; khi có thể, dùng `STRICT_STUBS` để lỗi xuất hiện trực tiếp trong kết quả chạy test.

**Phân biệt strictness với verification mode:** `verify(mock, times(2))` kiểm tra số lời gọi cụ thể. `STRICT_STUBS` kiểm tra việc **sử dụng stub** trong phiên test. Bạn có thể dùng `STRICT_STUBS` mà không cần verify mọi method, hoặc dùng `verify` cho một tương tác cần thiết mà không cần stub method đó.

## 3. Thiết lập `STRICT_STUBS` với JUnit 5

Trong một dự án dùng JUnit Jupiter và `mockito-junit-jupiter`, cách tiện lợi là `MockitoExtension`. Để diễn đạt rõ ý định của lớp test, đặt `@MockitoSettings(strictness = Strictness.STRICT_STUBS)`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class StrictExampleTest {
    @Mock
    PricePort prices;

    @Test
    void calculatesUsingConfiguredPrice() {
        when(prices.unitPrice("SKU-7")).thenReturn(150L);

        PriceService service = new PriceService(prices);

        assertEquals(300L, service.total("SKU-7", 2));
    }
}
```

Giả định `PricePort` và `PriceService` là các kiểu sau; đây là phần mã nghiệp vụ có thể đặt trong test source để thực hành:

```java
interface PricePort {
    long unitPrice(String sku);
}

final class PriceService {
    private final PricePort prices;

    PriceService(PricePort prices) {
        this.prices = prices;
    }

    long total(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return prices.unitPrice(sku) * quantity;
    }
}
```

Điều đáng chú ý:

- `MockitoExtension` tạo mock cho field `@Mock` và quản lý phiên Mockito theo vòng đời JUnit.
- `@MockitoSettings` biểu thị chính sách strictness cho test class.
- Stub `unitPrice("SKU-7")` **thực sự được dùng** khi `service.total("SKU-7", 2)` chạy.
- Assertion chứng minh kết quả nghiệp vụ bằng 300, chứ không chỉ chứng minh một stub trả 150.

Trong những phiên bản Mockito/JUnit Jupiter phổ biến hiện nay, `MockitoExtension` vốn đã hướng tới `STRICT_STUBS`; khai báo tường minh như trên giúp người đọc biết chắc chính sách mong muốn và tránh suy diễn từ cấu hình dự án. Cần dependency `mockito-core` và tích hợp `mockito-junit-jupiter` tương thích trong test runtime.

## 4. Stub không được dùng: `UnnecessaryStubbingException`

Một stub *unused* là cấu hình không được thực thi bằng lời gọi khớp trong test. Ví dụ, bài test kiểm tra đầu vào không hợp lệ nhưng lại stub việc tra cứu giá:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class UnusedStubDemoTest {
    @Mock
    PricePort prices;

    @Test
    void invalidQuantityShouldNotConsultPrices() {
        // Thiết lập THỪA, cố ý minh họa một test không đạt strictness:
        when(prices.unitPrice("SKU-7")).thenReturn(150L);

        PriceService service = new PriceService(prices);
        assertThrows(IllegalArgumentException.class,
            () -> service.total("SKU-7", 0));
        verifyNoInteractions(prices);
    }
}
```

Các assertion trong thân test có thể đều đúng: quantity bằng 0 nên service từ chối trước khi gọi `prices`. Nhưng stub `unitPrice("SKU-7")` **không bao giờ được dùng**. Khi extension kết thúc phiên test và kiểm tra stubbing, Mockito có thể báo:

```text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
```

Đây là ví dụ **chủ đích không pass** để học cách nhận biết lỗi. Không nên sửa bằng cách buộc SUT gọi `unitPrice` — vì điều đó trái quy tắc “dữ liệu sai thì không gọi dependency”.

### Cách sửa đúng: bỏ stub không cần thiết

```java
@Test
void invalidQuantityShouldNotConsultPrices() {
    // Không khai báo bất kỳ stub nào cho nhánh validation.
    PriceService service = new PriceService(prices);

    assertThrows(IllegalArgumentException.class,
        () -> service.total("SKU-7", 0));
    verifyNoInteractions(prices);
}
```

Đoạn sửa được đặt trong lớp test có field `@Mock PricePort prices` và extension như phía trên. Test giờ diễn đạt chính xác hợp đồng: khi quantity sai, không có tương tác nào với cổng giá.

**Lưu ý về thời điểm lỗi:** `UnnecessaryStubbingException` thường xuất hiện ở bước hoàn tất/kiểm tra phiên Mockito, không nhất thiết tại dòng `when(...)`. Nếu test đã thất bại vì lỗi khác, cơ chế báo cáo có thể ưu tiên lỗi ban đầu; vì vậy hãy đọc **stack trace và ngữ cảnh test** chứ không giả định chỉ có một loại vấn đề.

## 5. Sai đối số stubbing: `PotentialStubbingProblem`

Một vấn đề khác là test khai báo một stub cho đối số nhất định, nhưng mã đang kiểm thử gọi **cùng method với đối số khác**:

```java
@Test
void demonstratesMismatchedSku() {
    when(prices.unitPrice("SKU-7")).thenReturn(150L);
    PriceService service = new PriceService(prices);

    // SUT gọi unitPrice("SKU-8"), trong khi stub chỉ dành cho "SKU-7".
    service.total("SKU-8", 2);
}
```

Ở chế độ `STRICT_STUBS`, Mockito **có thể** phát hiện việc gọi method đã được stub với đối số không phù hợp và ném:

```text
org.mockito.exceptions.misusing.PotentialStubbingProblem:
Strict stubbing argument mismatch.
```

Thông báo này có nghĩa “đã cấu hình một stub có vẻ phù hợp với method, nhưng lời gọi thực tế lại mang đối số khác”. Nó thường phát hiện được:

- Typo trong mã test, ví dụ stub `"SKU-7"` nhưng SUT được gọi bằng `"SKU-8"`.
- SUT biến đổi/chuẩn hóa đối số sai.
- Test đang dùng fixture của một nhánh khác.
- Đối tượng kỳ vọng không bằng đối tượng thực tế theo `equals()` hoặc matcher.

**Không nên khẳng định mọi mismatch đều bắt buộc ném `PotentialStubbingProblem`.** Cơ chế phát hiện của Mockito có tính *heuristic*: nó còn xét vị trí và cách khai báo stubbing so với lời gọi, phiên bản thư viện và ngữ cảnh thực thi. Một lời gọi không khớp vẫn có thể nhận giá trị mặc định và stub cũ bị báo unused ở cuối. Dù lỗi biểu hiện theo cách nào, cần kiểm tra **đối số thật mà SUT đã truyền**.

### Sửa đúng theo hợp đồng

Nếu nghiệp vụ muốn tính giá cho `"SKU-8"`, hãy stub đúng đầu vào:

```java
@Test
void calculatesRequestedSku() {
    when(prices.unitPrice("SKU-8")).thenReturn(175L);
    PriceService service = new PriceService(prices);

    assertEquals(350L, service.total("SKU-8", 2));
}
```

Nếu service hợp lệ có thể tra cứu nhiều SKU khác nhau trong **cùng một test**, hãy tạo các stub tương ứng và bảo đảm chúng thật sự được dùng. Đừng tự động đổi matcher thành `anyString()` chỉ để lỗi biến mất: một stub quá rộng có thể che việc SUT gọi nhầm mã hàng.

## 6. Hai stub cho cùng một method: tránh hiểu nhầm lúc khai báo

Khi cần nhiều câu trả lời cho **cùng method nhưng khác đối số**, có một chi tiết kỹ thuật: biểu thức `when(mock.method(args))` tự thực hiện một invocation trong lúc thiết lập stub. Với một số cấu hình strict stubbing, lời gọi dùng để thiết lập stub thứ hai có thể bị hiểu là mismatch với stub thứ nhất.

Ví dụ mong đợi:

```java
when(prices.unitPrice("SKU-7")).thenReturn(150L);
when(prices.unitPrice("SKU-8")).thenReturn(175L);
```

Mockito có cơ chế hạn chế nhầm lẫn giữa lời gọi ở test và lời gọi từ SUT, nên **không phải lúc nào** hai dòng trên cũng gây vấn đề. Nhưng nếu gặp false positive, dạng `doReturn(...).when(mock)...` tránh gọi method theo cách `when(...)` cần đánh giá biểu thức:

```java
import static org.mockito.Mockito.doReturn;

doReturn(150L).when(prices).unitPrice("SKU-7");
doReturn(175L).when(prices).unitPrice("SKU-8");
```

Để cả hai stub được coi là sử dụng trong một test, mã đang kiểm thử phải thực sự gọi hai SKU:

```java
@Test
void computesTwoIndependentPrices() {
    doReturn(150L).when(prices).unitPrice("SKU-7");
    doReturn(175L).when(prices).unitPrice("SKU-8");

    PriceService service = new PriceService(prices);

    assertEquals(300L, service.total("SKU-7", 2));
    assertEquals(175L, service.total("SKU-8", 1));
}
```

Đây là hai lần gọi SUT trong **cùng kịch bản**, mỗi stub được dùng một lần. Trong các bài test riêng, hãy khai báo **chỉ stub của bài test tương ứng** thay vì luôn dựng cả hai.

**Đừng nhầm vấn đề “nhiều stub cho cùng method” với spy:** `doReturn` cũng hữu ích trên spy vì tránh chạy method thật lúc setup. Tuy nhiên, nguyên nhân ở đây là tránh invocation ở thời điểm khai báo stub trong ngữ cảnh strictness; cả hai đều là trường hợp dùng API do-family có chủ đích.

## 7. `@BeforeEach` và fixture chung: nguồn stub thừa phổ biến

Một cách viết có vẻ tiết kiệm dòng code:

```java
@BeforeEach
void setUp() {
    when(prices.unitPrice("SKU-7")).thenReturn(150L);
}
```

Nhưng nếu một lớp test có nhiều nhánh:

- Nhánh tính giá hợp lệ sử dụng `prices.unitPrice("SKU-7")`.
- Nhánh quantity không hợp lệ dừng trước khi đọc giá.
- Nhánh dùng SKU khác gọi `prices.unitPrice("SKU-8")`.

thì stub chung trong `setUp()` có thể trở thành **unused stub** ở các test không cần nó, hoặc gây mismatch. Đây là tín hiệu thiết kế có ích: một fixture dùng chung đang cấu hình **hành vi của dependency** ngay cả khi bài test không cần.

### Thiết kế lại fixture

Giữ phần khởi tạo dependency chung, nhưng **stub trong đúng test**:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class PriceServiceFocusedTest {
    @Mock
    PricePort prices;

    PriceService service;

    @BeforeEach
    void setUp() {
        service = new PriceService(prices);
    }

    @Test
    void validQuantityUsesPrice() {
        when(prices.unitPrice("SKU-7")).thenReturn(150L);

        assertEquals(300L, service.total("SKU-7", 2));
    }

    @Test
    void invalidQuantityDoesNotCallPrices() {
        assertThrows(IllegalArgumentException.class,
            () -> service.total("SKU-7", 0));
        verifyNoInteractions(prices);
    }
}
```

Đây là đoạn minh họa cấu trúc lớp test, cần import `@BeforeEach`, `@Test`, `@ExtendWith`, `MockitoExtension`, `MockitoSettings`, `Strictness`, `@Mock`, `when`, các assertion và `verifyNoInteractions` như những ví dụ trước. Kết quả:

- `@BeforeEach` chỉ tạo SUT với dependency được tiêm; không cài hành vi trả về không cần thiết.
- Stub được khai báo **gần hành vi mà nó hỗ trợ**, giúp người đọc hiểu quan hệ nhân quả.
- Test từ chối quantity sai không phải gánh một stub không được sử dụng.

Không nhất thiết mọi `@BeforeEach` chứa stub đều sai. Với một nhóm test nhỏ **thật sự luôn dùng cùng stub**, việc dùng setup chung có thể hợp lý. Nhưng khi strictness báo unused stubbing, hãy cân nhắc cấu trúc fixture trước khi tắt strictness.

## 8. `lenient()`: ngoại lệ có phạm vi hẹp, không phải cách xóa lỗi

Đôi khi một stub được dùng có điều kiện ở các nhánh khác nhau, và việc tái cấu trúc fixture ngay có thể không hợp lý. Mockito cho phép đánh dấu **một stub cụ thể** là lenient:

```java
import static org.mockito.Mockito.lenient;

lenient().when(prices.unitPrice("SKU-7"))
    .thenReturn(150L);
```

Stub này được miễn một số kiểm tra strict stubbing như unused stubbing và argument mismatch **liên quan đến chính stub ấy**. Những stub khác trong cùng test/session vẫn có thể được kiểm tra theo `STRICT_STUBS`. Đây là mức nới lỏng thường nên ưu tiên nếu thực sự cần một ngoại lệ.

### Ví dụ dùng trong giai đoạn chuyển đổi test

```java
@BeforeEach
void setUp() {
    // Tạm giữ fixture dùng chung khi di chuyển test cũ sang strict stubs.
    lenient().when(prices.unitPrice("SKU-7")).thenReturn(150L);
}
```

Nếu một vài test chưa dùng stub này, chúng không bị báo lỗi unused stubbing tương ứng. Tuy nhiên, đánh dấu lenient **không chứng minh fixture đúng**. Tốt hơn hết là tách stub vào test cần dùng khi có thể; đừng dùng `lenient()` chỉ để một test vốn đang gọi sai đối số có thể pass.

### Các mức phạm vi nới lỏng

| Phạm vi | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| Một stubbing | `lenient().when(mock.method()).thenReturn(value)` | Hẹp nhất; chỉ cấu hình được đánh dấu lenient |
| Một mock | Cấu hình strictness cho mock bằng API/annotation phù hợp phiên bản Mockito | Các stub thuộc mock đó có thể được nới lỏng |
| Một test class/session | `@MockitoSettings(strictness = Strictness.LENIENT)` | Rộng; vô hiệu nhiều lợi ích của strict stubbing |

Không nên chuyển cả test class sang `LENIENT` chỉ vì một stub setup bị thừa. Nếu lỗi phản ánh một bug thực (SUT gọi sai tham số), việc nới lỏng có thể làm mất tín hiệu chẩn đoán hữu ích.

## 9. Strictness được kiểm tra theo **vòng đời** nào?

Mockito cần biết lúc nào một phiên test bắt đầu và kết thúc để kiểm tra những stub đã khai báo có được dùng hay không. Cách cấu hình strictness có ý nghĩa nhất khi dùng cùng một **Mockito session** do test framework quản lý.

### 9.1. Với `MockitoExtension`

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MyTest {
    @Mock
    PricePort prices;
}
```

JUnit Jupiter cùng extension quản lý việc khởi tạo mock và kết thúc phiên ở từng test. Bạn không cần tự gọi `openMocks(this)` bên cạnh extension để khởi tạo cùng field; làm như vậy có thể tạo mock trùng hoặc vòng đời rối.

### 9.2. Tự quản lý bằng `MockitoSession`

Khi không dùng extension, `MockitoSession` cho phép cấu hình strictness và hoàn tất phiên rõ ràng:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockitoSession;
import static org.mockito.Mockito.when;

class ManualMockitoSessionTest {
    @Mock
    PricePort prices;

    MockitoSession session;

    @BeforeEach
    void startMockito() {
        session = mockitoSession()
            .initMocks(this)
            .strictness(Strictness.STRICT_STUBS)
            .startMocking();
    }

    @AfterEach
    void finishMockito() {
        session.finishMocking();
    }

    @Test
    void calculatesPrice() {
        when(prices.unitPrice("SKU-7")).thenReturn(150L);
        assertEquals(300L, new PriceService(prices).total("SKU-7", 2));
    }
}
```

`session.finishMocking()` là bước quan trọng: Mockito có thể kiểm tra các stub chưa dùng và các vấn đề còn lại khi phiên kết thúc. Nếu bỏ bước này, bạn có thể không nhận đầy đủ lợi ích của strictness và gây rò rỉ vòng đời mock/session.

**Chỉ chọn một cơ chế quản lý:** sử dụng `MockitoExtension` **hoặc** `MockitoSession` thủ công cho cùng lớp test. Không tạo hai phiên Mockito chồng nhau chỉ để “cho chắc”.

### 9.3. `MockitoAnnotations.openMocks(...)` có tự bật `STRICT_STUBS` không?

`openMocks(this)` chủ yếu khởi tạo annotation như `@Mock`, `@Spy`, `@Captor`, rồi trả `AutoCloseable` để quản lý tài nguyên. **Đừng tự kết luận** việc gọi `openMocks` đơn lẻ đã thiết lập chính sách `STRICT_STUBS` giống `MockitoExtension`. Nếu cần strictness có quản lý phiên, dùng extension hoặc `MockitoSession` như ví dụ.

## 10. Tự động xác minh lời gọi đã được stub và `verifyNoMoreInteractions`

Một tiện ích của `STRICT_STUBS` là giảm sự trùng lặp giữa stubbing và verification khi dùng `verifyNoMoreInteractions(...)`. Xem ví dụ:

```java
@Test
void stubbedCallCanCountAsVerifiedWithStrictStubs() {
    when(prices.unitPrice("SKU-7")).thenReturn(150L);

    PriceService service = new PriceService(prices);
    assertEquals(300L, service.total("SKU-7", 2));

    // Trong STRICT_STUBS, lời gọi khớp stub đã được coi là verified
    // cho mục đích kiểm tra không còn lời gọi chưa xác minh.
    verifyNoMoreInteractions(prices);
}
```

Ý nghĩa:

- `unitPrice("SKU-7")` đã được dùng đúng stub.
- Khi kiểm tra `verifyNoMoreInteractions(prices)` trong strict stubbing, không nhất thiết phải viết thêm `verify(prices).unitPrice("SKU-7")` chỉ để xác nhận lại lời gọi đã dùng stub.
- **Lời gọi khác không được stub hoặc verify** vẫn có thể khiến `verifyNoMoreInteractions` thất bại.

Không nhầm với `verifyNoInteractions(prices)`: API này sẽ thất bại vì mock **đã nhận lời gọi**, dù lời gọi đó có stub và đã được tính là verified.

**Quan trọng:** `verifyNoMoreInteractions` không phải bước bắt buộc trong mọi test. Nếu service được phép thực hiện thêm những tương tác phụ không thuộc yêu cầu, áp dụng “không còn lời gọi nào khác” sẽ tạo test dễ vỡ. Với ví dụ `PriceService`, assertion `assertEquals(300L, ...)` có thể đã đủ.

## 11. Argument matcher và `ArgumentCaptor` trong strict stubbing

Vì strict stubbing quan tâm đối số của lời gọi, các matcher phải mô tả đúng điều test kỳ vọng. Ví dụ:

```java
import static org.mockito.ArgumentMatchers.eq;

when(prices.unitPrice(eq("SKU-7"))).thenReturn(150L);
```

`eq("SKU-7")` vẫn chỉ khớp giá trị đó, giống literal trong `when(prices.unitPrice("SKU-7"))`. Dùng matcher **không tự động làm stub rộng hơn**.

Nếu dependency nhận một DTO:

```java
record PriceRequest(String sku, String market, String traceId) {}

interface QuotePort {
    long quote(PriceRequest request);
}
```

và `traceId` biến thiên nhưng hợp đồng chỉ yêu cầu `sku` và `market`, stub theo toàn bộ record có thể không khớp vì `record.equals` so sánh cả ba trường. Có thể dùng matcher theo điều kiện nghiệp vụ:

```java
import static org.mockito.ArgumentMatchers.argThat;

when(quotes.quote(argThat((PriceRequest request) ->
    request != null
        && "SKU-7".equals(request.sku())
        && "VN".equals(request.market())
))).thenReturn(150L);
```

Đoạn snippet giả định `quotes` là mock được tạo ở test và SUT sẽ gọi `quote(...)`. Matcher phải thuần túy, không cập nhật trạng thái hoặc gọi tài nguyên ngoài. Nếu quy tắc cần bao gồm `traceId`, hãy đưa điều kiện đó vào; mục tiêu không phải làm test yếu đi chỉ để “né” mismatch.

Với các lời gọi đã xảy ra, `ArgumentCaptor` có thể giúp nhìn đối số thật:

```java
import org.mockito.ArgumentCaptor;
import static org.mockito.Mockito.verify;

ArgumentCaptor<PriceRequest> captor =
    ArgumentCaptor.forClass(PriceRequest.class);
verify(quotes).quote(captor.capture());

assertEquals("SKU-7", captor.getValue().sku());
assertEquals("VN", captor.getValue().market());
```

Đây là **đoạn thay thế dành cho verification**, khi test đã chạy SUT và gọi mock. Nó không phải cách chữa bằng mọi giá khi `STRICT_STUBS` báo lỗi: trước hết phải xác định SUT gọi sai hay stub khai báo sai. Captor phù hợp khi cần xem đối số thực tế và assert từng field; `argThat` phù hợp để định nghĩa điều kiện khớp ngay trong stubbing.

## 12. Chẩn đoán lỗi strictness theo từng bước

```mermaid
flowchart TD
    A["Test thất bại khi STRICT_STUBS bật"] --> B{"Loại lỗi là gì?"}
    B -- "UnnecessaryStubbingException" --> C["Tìm stub không được dùng"]
    C --> D{"Kịch bản có cần stub đó không?"}
    D -- "Không" --> E["Xóa stub hoặc chuyển khỏi setup chung"]
    D -- "Có" --> F["Kiểm tra nhánh chạy và đối số SUT"]
    B -- "PotentialStubbingProblem" --> G["Đối chiếu tham số stub và lời gọi"]
    G --> H{"Lời gọi SUT đúng hợp đồng?"}
    H -- "Không" --> I["Sửa logic / dữ liệu đầu vào SUT"]
    H -- "Có" --> J["Sửa stub, matcher hoặc kiểu đối sánh"]
    J --> K["Nếu false positive: dùng doReturn khi tạo nhiều stub"]
    K --> L["Chỉ cân nhắc lenient hẹp khi thật cần"]
    F --> H
```

### Khi thấy `UnnecessaryStubbingException`

1. Xem vị trí stubbing trong stack trace hoặc thông báo Mockito.
2. Tìm test nào đã khai báo stub đó: nằm ngay trong `@Test`, trong `@BeforeEach` hay helper dùng chung?
3. Hỏi mã đang kiểm thử có **nên** gọi method ấy không. Nếu không, **xóa stub**.
4. Nếu nên gọi, xem nhánh thực thi, tham số và điều kiện. Test có đang vô tình đi vào nhánh validation/early return?
5. Chỉ sau khi hiểu yêu cầu mới cân nhắc `lenient()`.

### Khi thấy `PotentialStubbingProblem`

1. Đọc giá trị đối số trong stub và lời gọi thực tế; chú ý khác biệt chữ hoa/thường, ID, kiểu số và `null`.
2. Với DTO, xem `equals()`; với `BigDecimal`, chú ý `equals` xét `scale`. Nếu cần, dùng matcher theo hợp đồng thay vì so khớp mọi field.
3. Nếu cùng method có nhiều stub, kiểm tra mẫu `when(...)` và cân nhắc `doReturn(...).when(...)` để tránh cách gọi trong lúc setup gây nhầm lẫn.
4. Nếu lỗi là một *false positive* hợp lệ, có thể nới lỏng đúng stub nhưng phải ghi rõ lý do; không tắt cả lớp test trước khi xác định nguyên nhân.

## 13. Những giới hạn cần hiểu đúng

| Ngộ nhận | Thực tế |
| --- | --- |
| `STRICT_STUBS` kiểm tra mọi method của mock đều đã stub | Không; lời gọi chưa stub thường vẫn nhận default answer |
| Bật strict là mọi test chắc chắn đúng nghiệp vụ | Không; vẫn cần assertion về kết quả và tương tác quan trọng |
| Có stub thừa chắc chắn nghĩa là production code sai | Không; có thể chỉ là setup copy thừa |
| Mismatch chắc chắn phải ném `PotentialStubbingProblem` tại đúng dòng | Không; detection có heuristic, version và ngữ cảnh |
| `lenient()` làm test đúng hơn | Không; nó giảm kiểm tra và có thể che bug |
| `STRICT_STUBS` buộc verify mọi lời gọi | Không; nó có thể tự đánh dấu lời gọi khớp stub cho mục đích `verifyNoMoreInteractions` |
| `verifyNoMoreInteractions` nên đặt cuối mọi test | Không; có thể khóa test vào tương tác phụ không phải hợp đồng |
| Mock và spy giống nhau khi strictness bật | Không; spy có thể chạy method thật, nên còn cần cân nhắc `doReturn`/`doNothing` |
| `openMocks` và `MockitoExtension` có lifecycle hoàn toàn như nhau | Không; cơ chế quản lý strictness/session cần được chọn rõ ràng |

### Một test đúng không phải test có nhiều verify nhất

Với `PriceService`, kịch bản hợp lệ có thể chỉ cần:

```java
when(prices.unitPrice("SKU-7")).thenReturn(150L);
assertEquals(300L, new PriceService(prices).total("SKU-7", 2));
```

Khi strictness bật, test sẽ phát hiện stub không được dùng hoặc một số mismatch, còn assertion bảo đảm tính toán đúng trên kết quả từ dependency. Nếu thêm `verify(prices).unitPrice("SKU-7")`, `verifyNoMoreInteractions(prices)` và `InOrder` chỉ vì muốn “chặt hơn”, ta có thể đang kiểm tra quá nhiều **chi tiết triển khai**, không thêm ý nghĩa nghiệp vụ.

Ngược lại, nếu hợp đồng quy định **không gọi cổng giá khi quantity không hợp lệ**, `verifyNoInteractions(prices)` là kiểm tra độc lập có giá trị, ngay cả khi không có stub nào trong test đó.

## 14. Bài tập thực hành

**Tình huống A — stub thừa**

```java
@Test
void rejectsZeroQuantity() {
    when(prices.unitPrice("SKU-7")).thenReturn(150L);

    assertThrows(IllegalArgumentException.class,
        () -> new PriceService(prices).total("SKU-7", 0));
}
```

*Câu hỏi:* sửa thế nào để vẫn bảo vệ quy tắc validation và không vi phạm strictness?

**Đáp án:** bỏ dòng `when(...)` vì nhánh quantity bằng 0 không cần giá. Có thể thêm `verifyNoInteractions(prices)` nếu yêu cầu là không được chạm tới dependency.

**Tình huống B — stub sai đối số**

```java
when(prices.unitPrice("SKU-7")).thenReturn(150L);
assertEquals(350L, new PriceService(prices).total("SKU-8", 2));
```

*Câu hỏi:* nên đổi sang `anyString()` để test pass không?

**Đáp án:** chưa nên. Trước tiên làm rõ yêu cầu là `SKU-8` có đơn giá bao nhiêu và stub đúng SKU được gọi. Nếu cần cả hai SKU, tạo đúng các stub và xác minh sử dụng; matcher rộng chỉ phù hợp khi **mọi SKU đều thực sự chấp nhận cùng một đơn giá trong hợp đồng test**.

**Tình huống C — shared setup**

Một lớp test khai báo stub `unitPrice("SKU-7")` trong `@BeforeEach`. Nửa số test kiểm tra lỗi đầu vào, nửa còn lại kiểm tra giá hợp lệ.

*Câu hỏi:* cách khắc phục nên ưu tiên?

**Đáp án:** giữ `@BeforeEach` cho tạo SUT/fixture cần thiết, chuyển stubbing vào test dùng giá. Nếu phải giữ stub chung vì ràng buộc chuyển đổi đặc biệt, có thể dùng `lenient()` ở **đúng stubbing** và ghi rõ lý do, rồi lên kế hoạch loại bỏ.

**Tình huống D — verify quá mức**

Trong `STRICT_STUBS`, test đã stub `prices.unitPrice("SKU-7")` và assert kết quả 300. Có bắt buộc thêm `verify(prices).unitPrice("SKU-7")` không?

**Đáp án:** không. Nếu kết quả đã bảo vệ hợp đồng và tương tác chỉ là chi tiết thực thi, verify thêm có thể dư. Trong tình huống cần `verifyNoMoreInteractions`, strict stubs còn hỗ trợ tự xác minh những lời gọi khớp stub.

## 15. Checklist trước khi hoàn tất test với `STRICT_STUBS`

1. **Mock có đúng vai trò?** Dùng mock cho dependency cần cô lập, tránh mock chính SUT rồi chỉ kiểm tra stub do test tạo.
2. **Stub gắn với kịch bản?** Chỉ khai báo các câu trả lời test thực sự cần.
3. **Đối số khớp hợp đồng?** Kiểm tra giá trị và matcher; tránh `any()` quá rộng chỉ để test không báo mismatch.
4. **Vòng đời rõ ràng?** Dùng `MockitoExtension` hoặc `MockitoSession` và hoàn tất phiên đúng cách.
5. **Không dùng stub chung vô điều kiện?** Khi test có nhiều nhánh, chuyển stubbing vào đúng test cần dùng.
6. **Đã hiểu nguyên nhân exception?** `UnnecessaryStubbingException` thường chỉ ra stub không được dùng; `PotentialStubbingProblem` gợi ý sai đối số có thể xảy ra.
7. **Lenient có lý do cụ thể?** Ưu tiên nới lỏng một stub thay vì cả test class; bỏ lenient không cần thiết khi sửa fixture.
8. **Assertion bảo vệ hành vi?** Strictness không thay thế `assertEquals`, `assertThrows` và các assertion về kết quả.
9. **Verification vừa đủ?** Chỉ dùng `verify`, `never`, `ArgumentCaptor` hoặc `InOrder` khi chúng thể hiện yêu cầu nghiệp vụ cụ thể.
10. **Test còn bền khi refactor?** Không khóa vào mọi lời gọi nội bộ hoặc metadata không liên quan chỉ vì Mockito có thể ghi nhận.

### Câu hỏi tự kiểm tra

**Câu 1.** `STRICT_STUBS` có bắt mọi method chưa stub của mock phải ném exception không?

**Trả lời:** Không. Nó tập trung vào stub thừa, khả năng mismatch và hỗ trợ verification; method chưa stub vẫn thường dùng default answer.

**Câu 2.** `UnnecessaryStubbingException` thường xuất hiện khi nào?

**Trả lời:** Khi Mockito kiểm tra phiên test và phát hiện một stub đã khai báo nhưng không được sử dụng. Thường nên xóa stub thừa hoặc sửa nhánh/đối số đúng hợp đồng.

**Câu 3.** Nếu stub `find("A")` nhưng SUT gọi `find("B")`, Mockito có luôn ném `PotentialStubbingProblem` không?

**Trả lời:** Không bảo đảm trong mọi ngữ cảnh. Đây là phát hiện dựa trên heuristic; cần đọc thông báo thực tế và xác minh giá trị đối số, không dựa vào loại exception duy nhất.

**Câu 4.** Khi nào dùng `lenient()`?

**Trả lời:** Chỉ khi có lý do cụ thể, ví dụ tạm thời giữ một stub tùy chọn trong fixture cũ. Ưu tiên tách stub vào test cần dùng; không áp dụng `LENIENT` cho toàn bộ lớp chỉ để che lỗi.

**Câu 5.** `verifyNoMoreInteractions(mock)` có yêu cầu verify lại mọi lời gọi khớp stub dưới `STRICT_STUBS` không?

**Trả lời:** Không. Lời gọi đã khớp stub có thể được tính là verified cho cơ chế này, nhưng các tương tác chưa được xác minh khác vẫn có thể làm kiểm tra thất bại.

**Câu 6.** Vì sao chỉ gọi `MockitoAnnotations.openMocks(this)` chưa đủ để khẳng định đang dùng chính sách `STRICT_STUBS`?

**Trả lời:** Vì `openMocks` chủ yếu khởi tạo annotation và trả tài nguyên cần đóng. Muốn có vòng đời strictness có kiểm tra phiên rõ ràng, nên dùng `MockitoExtension` hoặc `MockitoSession` với `Strictness.STRICT_STUBS`.

**Ghi nhớ:** `STRICT_STUBS` là chính sách giúp **stub trong test được khai báo có chủ đích và được sử dụng đúng**. `UnnecessaryStubbingException` gợi ý cấu hình thừa; `PotentialStubbingProblem` có thể gợi ý sai đối số. Khi gặp lỗi, ưu tiên làm rõ hợp đồng, sửa stub/fixture và kiểm tra nhánh SUT; chỉ dùng `lenient()` với ngoại lệ có phạm vi hẹp. Kết hợp strict stubbing với assertion nghiệp vụ và verification vừa đủ sẽ giúp unit test Java cô lập dependency tốt hơn, dễ chẩn đoán hơn và ít vỡ khi refactor.
