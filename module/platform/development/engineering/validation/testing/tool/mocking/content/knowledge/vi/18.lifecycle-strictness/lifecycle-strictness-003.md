# Phân biệt chế độ `STRICT_STUBS`, `WARN` và `LENIENT`

## Mục tiêu học tập

Khi dùng Mockito để cô lập phụ thuộc trong unit test Java, ta thường tập trung vào `when(...).thenReturn(...)`, argument matcher và `verify(...)`. Tuy nhiên, một bản stub **không được sử dụng**, hoặc một lời gọi nhận **đối số khác với đối số đã stub**, có thể là dấu hiệu test viết nhầm hoặc mã production đang đi sai nhánh. Mockito có cơ chế **strictness** giúp phát hiện những tình huống này.

Trong chương **Vòng đời và độ nghiêm ngặt** của module thực hành test double và Mockito, bạn sẽ học cách:

- Phân biệt hành vi của `Strictness.STRICT_STUBS`, `Strictness.WARN` và `Strictness.LENIENT`.
- Hiểu ý nghĩa của `UnnecessaryStubbingException`, `PotentialStubbingProblem` và cảnh báo `MockitoHint`.
- Phân biệt **stubbing** với **verification**: strictness không tự chứng minh SUT đúng nghiệp vụ.
- Cấu hình strictness cho test JUnit 5 qua `MockitoExtension` và `@MockitoSettings`.
- Chỉ dùng `lenient()` cho **một stub có lý do chính đáng**, thay vì vô hiệu hóa kiểm tra trên toàn bộ test suite.
- Quản lý vòng đời mock để test độc lập, dễ bảo trì và ít dễ vỡ khi refactor.

## 1. “Độ nghiêm ngặt” áp dụng lên điều gì?

Xét một mock catalog trong test:

```java
PriceCatalog catalog = org.mockito.Mockito.mock(PriceCatalog.class);

// Stubbing: mô tả câu trả lời giả định.
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
```

Lệnh trên chỉ quy định kết quả **nếu** mock nhận lời gọi `unitPriceCents("SKU-7")`. Nó không buộc SUT phải gọi catalog. Nếu SUT không gọi phương thức ấy, hoặc thay vì `"SKU-7"` lại gọi `"SKU-8"`, stub có thể không được dùng.

Hai câu hỏi liên quan đến strictness:

1. **Stub thừa:** test thiết lập một câu trả lời nhưng không có lời gọi nào sử dụng nó. Có thể test đang thừa setup, hoặc SUT đã bỏ qua một bước quan trọng.
2. **Sai đối số:** test stub một phương thức với đối số A nhưng mã thực thi lại gọi cùng phương thức với B. Có thể người viết test nhầm dữ liệu, hoặc SUT truyền sai tham số.

Mockito không thể hiểu toàn bộ yêu cầu nghiệp vụ của ứng dụng. Nó dùng tín hiệu kỹ thuật để **đưa lỗi ra sớm hơn**. Vì vậy, strictness nên được xem là công cụ hỗ trợ chất lượng test, không phải tiêu chí duy nhất để quyết định một test đúng.

## 2. So sánh nhanh ba chế độ

Trong Mockito, `Strictness` là enum thuộc package `org.mockito.quality.Strictness`.

| Hành vi | `STRICT_STUBS` | `WARN` | `LENIENT` |
|---|---|---|---|
| Stub khai báo nhưng không dùng | Thường báo **`UnnecessaryStubbingException`** khi kết thúc vòng đời test | Phát **gợi ý/cảnh báo** qua cơ chế `MockitoHint` khi được tích hợp phù hợp | Không báo lỗi do kiểm tra unused stubbing |
| Có dấu hiệu gọi stub với đối số khác | Có thể **fail sớm** bằng `PotentialStubbingProblem` khi khớp điều kiện phát hiện | Phát gợi ý/cảnh báo thay vì fail bằng strictness | Không kiểm tra lỗi strict-stubbing mismatch |
| Tương tác với `verifyNoMoreInteractions(...)` | Lời gọi đã khớp stub được **tự động xem là đã verify** cho mục đích này | Không có tiện ích tự verify đó | Không có tiện ích tự verify đó |
| Mức phản hồi | Fail test khi phát hiện vi phạm | Cảnh báo, thường không làm fail test | Hầu như không can thiệp |
| Nên dùng khi nào? | **Mặc định được khuyến khích** cho unit test thông thường | Giai đoạn chuyển đổi hoặc muốn quan sát cảnh báo | Ngoại lệ có chủ đích, với phạm vi nhỏ nhất |

**Điểm cần phân biệt:** `WARN` không có nghĩa là “cho chạy `STRICT_STUBS` nhưng đổi exception thành một log trong mọi trường hợp”. Những cảnh báo phụ thuộc vào cách framework/plugin tích hợp vòng đời Mockito và trường hợp thực tế. `LENIENT` không cho phép mọi thao tác Mockito sai cú pháp: chẳng hạn lỗi trộn matcher với literal vẫn có thể bị phát hiện.

### Tình hình phiên bản

Các dự án dùng **Mockito hiện đại với JUnit Jupiter và `MockitoExtension`** thường vận hành ở `STRICT_STUBS` mặc định. Dự án dùng runner, rule, phiên bản Mockito cũ hoặc tự khởi tạo mock không qua quản lý vòng đời có thể có mặc định khác. Đừng kết luận chế độ đang dùng chỉ từ việc nhìn thấy `@Mock`: hãy xem phiên bản, extension và cấu hình.

Các ví dụ dưới đây giả định **Java 17+, JUnit 5, Mockito Core và `mockito-junit-jupiter`** tương thích.

## 3. SUT thật để minh họa

Ta xây một dịch vụ báo giá với catalog và cổng audit:

```java
interface PriceCatalog {
    long unitPriceCents(String sku);
}

interface QuoteAudit {
    void recordQuote(String sku, long totalCents);
}

final class QuoteService {
    private final PriceCatalog catalog;
    private final QuoteAudit audit;

    QuoteService(PriceCatalog catalog, QuoteAudit audit) {
        this.catalog = catalog;
        this.audit = audit;
    }

    long quote(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        long unitPrice = catalog.unitPriceCents(sku);
        if (unitPrice <= 0) {
            throw new IllegalStateException("Missing or invalid unit price");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        audit.recordQuote(sku, total);
        return total;
    }
}
```

Trong test, **`QuoteService` là đối tượng thật**. `PriceCatalog` và `QuoteAudit` là các dependency được mock để cô lập truy vấn giá và việc ghi audit. Đây là ranh giới phù hợp để thực hành stubbing, argument matcher và verification.

**Đường đi thành công** không có stub thừa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceStrictTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void calculatesAndAuditsQuote() {
        // Given
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        QuoteService service = new QuoteService(catalog, audit);

        // When
        long total = service.quote("SKU-7", 2);

        // Then
        assertEquals(5_000L, total);
        verify(audit).recordQuote("SKU-7", 5_000L);
    }
}
```

Điều đáng chú ý: test không cần `verify(catalog).unitPriceCents("SKU-7")` chỉ để chứng minh một lời gọi đã được stub. Assertion `5_000L` đã bảo vệ kết quả tính toán; `verify(audit)` bảo vệ side effect có ý nghĩa nghiệp vụ. Nếu chính việc đọc catalog là một hợp đồng cần kiểm tra, thêm verification có chọn lọc vẫn hoàn toàn hợp lệ.

## 4. `STRICT_STUBS`: phát hiện stub không được sử dụng

Giả sử test chỉ muốn kiểm tra validation, nhưng vẫn stub catalog:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class UnusedStubbingExampleTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void rejectsBlankSku() {
        // Stub này KHÔNG được dùng vì service dừng ở validation.
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        QuoteService service = new QuoteService(catalog, audit);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 2)
        );
    }
}
```

Ở chế độ `STRICT_STUBS`, assertion `assertThrows` có thể PASS nhưng sau đó **MockitoExtension phát hiện stub không dùng** khi hoàn tất test và báo `UnnecessaryStubbingException`.

Điều này không nói rằng quy tắc validation sai. Nó nói rằng **giai đoạn Arrange không khớp hành vi cần kiểm tra**, khiến test mang dữ liệu giả vô nghĩa và dễ tạo hiểu lầm.

Cách sửa tốt nhất là **xóa stub thừa**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Trong test đã có @Mock catalog, @Mock audit:
QuoteService service = new QuoteService(catalog, audit);

assertThrows(
    IllegalArgumentException.class,
    () -> service.quote(" ", 2)
);
verifyNoInteractions(catalog, audit);
```

Nếu yêu cầu là “đầu vào không hợp lệ không được đọc giá và không ghi audit”, `verifyNoInteractions` bảo vệ ranh giới nghiệp vụ rất rõ. Không cần làm test lenient chỉ để giữ lại một dòng `when(...)` không có tác dụng.

### Khi nào có thể có stub thừa dù test vẫn đúng?

Một tình huống phổ biến là khai báo nhiều stub trong `@BeforeEach`, nhưng các test đi theo nhánh khác nhau:

```java
// @BeforeEach cho mọi test:
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);

// Test A: service.quote("SKU-7", 2) -> dùng stub.
// Test B: service.quote("", 2) -> dừng trước khi dùng stub.
```

Ở `STRICT_STUBS`, test B có thể bị báo unused stubbing. Không nên vội vô hiệu hóa kiểm tra cho toàn lớp. Hãy **chuyển stub vào riêng test A** hoặc tạo helper setup chỉ gọi ở những test thực sự cần dữ liệu ấy.

## 5. `STRICT_STUBS`: nhận diện đối số không khớp

Một trường hợp khác là test đã stub `"SKU-7"`, nhưng SUT lại gọi catalog với `"SKU-8"`:

```java
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);

// SUT gọi với SKU-8, không khớp stub SKU-7.
service.quote("SKU-8", 2);
```

Trong những điều kiện được Mockito nhận diện là **stubbing argument mismatch**, `STRICT_STUBS` có thể ném `PotentialStubbingProblem` sớm. Cơ chế này dùng các dấu hiệu/heuristic để phân biệt lỗi nhầm đối số với việc test cố ý gọi phương thức theo nhiều cách; **không có bảo đảm mọi lời gọi khác đối số đều ném đúng exception ấy**.

Nếu mismatch không bị chặn sớm, lời gọi không được stub thường nhận giá trị mặc định của mock (ở đây `long` là `0L`), và chính `QuoteService` sẽ ném `IllegalStateException("Missing or invalid unit price")`. Ngoài ra, stub `"SKU-7"` vẫn chưa sử dụng và có thể bị báo ở cuối test.

**Đừng sửa bằng `lenient()` trước khi tìm nguyên nhân.** Hãy hỏi:

- SUT cần thật sự gọi `"SKU-7"` hay `"SKU-8"`?
- Test đã stub nhầm giá trị, hay SUT biến đổi SKU sai?
- Nếu nhiều SKU đều hợp lệ, nên khai báo hai stub rõ ràng hay dùng matcher như `anyString()`?
- Nếu mã cần chính xác một SKU, matcher rộng có làm che lỗi không?

Ví dụ nếu nghiệp vụ yêu cầu giữ đúng `"SKU-7"`, cách kiểm tra có ý nghĩa là:

```java
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
assertEquals(5_000L, service.quote("SKU-7", 2));
verify(audit).recordQuote("SKU-7", 5_000L);
```

`STRICT_STUBS` giúp nhìn thấy dấu hiệu sai; **assertion và verification vẫn quyết định yêu cầu nghiệp vụ được bảo vệ đến đâu**.

### Stubbing nhiều đối số cho cùng một phương thức

Với một số cách stubbing, `when(mock.method(...))` có thể gây khó khăn cho heuristic strictness khi bạn định cấu hình nhiều lời gọi khác đối số. Khi đó, một phương án có chủ đích là họ `doReturn(...).when(mock)...` hoặc `BDDMockito.willReturn(...).given(mock)...`:

```java
import static org.mockito.Mockito.doReturn;

doReturn(2_500L).when(catalog).unitPriceCents("SKU-7");
doReturn(3_000L).when(catalog).unitPriceCents("SKU-8");
```

Lưu ý: điều này **không tắt `STRICT_STUBS`**. Mỗi stub vẫn cần có ý nghĩa và được dùng trong test theo quy tắc strictness. Đừng dùng `doReturn` để che một mismatch vốn phải khiến test thất bại.

## 6. `WARN`: nhìn thấy tín hiệu nhưng không ép test fail

`Strictness.WARN` ghi lại gợi ý về các vấn đề stubbing thông qua hệ thống **`MockitoHint`** khi tích hợp vòng đời phù hợp. Nó hữu ích khi chuyển một bộ test cũ sang strict stubbing và muốn hiểu mức độ setup thừa trước khi siết chế độ.

Cấu hình JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.WARN)
class QuoteServiceWarningModeTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void warnsAboutUnusedStubWithoutFailingForThatReason() {
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        QuoteService service = new QuoteService(catalog, audit);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 2)
        );
    }
}
```

Với tích hợp Mockito hỗ trợ, test này có thể in một **hint về stub thừa** nhưng không bị `UnnecessaryStubbingException` chỉ vì dùng `WARN`. Test **vẫn FAIL bình thường** nếu assertion của JUnit thất bại hoặc SUT ném ngoại lệ không mong muốn.

Không nên coi việc “CI xanh” ở `WARN` là bằng chứng không có vấn đề. Cảnh báo chỉ có giá trị nếu đội ngũ đọc, phân loại và sửa chúng. Nếu CI không lưu console output hoặc test runner lọc thông báo, hint có thể bị bỏ lỡ.

### Kế hoạch chuyển `WARN` sang `STRICT_STUBS`

1. Chạy các test với `WARN` và ghi nhận cảnh báo.
2. Xóa stubbing không dùng, nhất là setup chung ở `@BeforeEach`.
3. Phân biệt mismatch do test sai, SUT sai và những trường hợp cố ý khác đối số.
4. Đặt assertion/verify đúng hợp đồng, tránh matcher quá rộng.
5. Chuyển sang `STRICT_STUBS` và giữ các ngoại lệ lenient ở phạm vi nhỏ nhất.

Nếu dự án mới bắt đầu viết test, thường không có lý do để chọn `WARN` làm chế độ mặc định dài hạn.

## 7. `LENIENT`: bỏ qua kiểm tra strict-stubbing, không phải bỏ qua mọi lỗi

`Strictness.LENIENT` không báo lỗi/cảnh báo strictness đối với unused stubs và stubbing argument mismatch theo các quy tắc được nêu ở trên. Điều đó đôi khi cần trong một test cũ có setup đặc thù, nhưng cũng làm mất tín hiệu có thể phát hiện lỗi sớm.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class QuoteServiceLenientModeTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void allowsAnUnusedStub() {
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        QuoteService service = new QuoteService(catalog, audit);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 2)
        );
    }
}
```

Test trên minh họa khả năng của chế độ, **không phải gợi ý thiết kế tốt**: đơn giản nhất vẫn là xóa stub không dùng. Ở chế độ lenient, test vẫn kiểm tra assertion, Mockito vẫn cho phép verification và các lỗi như `InvalidUseOfMatchersException` không trở thành hợp lệ.

### Ưu tiên `lenient()` ở đúng một stubbing

Khi có lý do thực tế cho một stub đôi khi được dùng (ví dụ cấu hình dùng chung theo nhiều đường đi), hãy cân nhắc **giảm strictness ở một stub** thay vì toàn bộ lớp:

```java
import static org.mockito.Mockito.lenient;

// Chỉ stub này được đánh dấu lenient.
lenient().when(catalog.unitPriceCents("SKU-7"))
    .thenReturn(2_500L);
```

Trên test dùng `STRICT_STUBS`, stub cụ thể ấy không bị kiểm tra lỗi unused stubbing và stubbing argument mismatch như một stub strict thông thường; **các stub khác vẫn chịu kiểm tra**.

Nhưng lenient có cái giá của nó: khi service gọi sai `"SKU-8"`, stub `"SKU-7"` bị bỏ qua và bạn không còn tín hiệu mismatch strictness từ chính stub đó. Vì thế, hãy bảo đảm assertion/verify vẫn đủ mạnh, đặc biệt ở dữ liệu quan trọng như ID, giá tiền hoặc trạng thái thanh toán.

### Nguyên tắc giảm strictness có kiểm soát

**Ưu tiên xử lý theo thứ tự:**

1. Xóa stub không dùng.
2. Đưa setup vào đúng test cần nó.
3. Sửa test hoặc SUT khi đối số không khớp.
4. Nếu cần, sửa thiết kế fixture hoặc dùng một fake nhỏ, xác định.
5. **Chỉ sau đó** dùng `lenient()` cho stub có lý do được ghi rõ.

Không đặt `@MockitoSettings(strictness = Strictness.LENIENT)` cho cả test class chỉ để làm mất một cảnh báo ở một phương thức.

## 8. Strictness và `verifyNoMoreInteractions` có quan hệ gì?

`verifyNoMoreInteractions(mock)` hỏi liệu mock có **lời gọi nào chưa được verification ghi nhận** hay không. Trong `STRICT_STUBS`, Mockito xem các lời gọi **đã khớp stub** là được verify tự động cho mục đích này. Điều đó giảm những dòng `verify` lặp lại chỉ để thỏa `verifyNoMoreInteractions`.

Ví dụ với scope đang quản lý bởi `MockitoExtension` và `STRICT_STUBS`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

// Given
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
QuoteService service = new QuoteService(catalog, audit);

// When
assertEquals(5_000L, service.quote("SKU-7", 2));

// Then
verify(audit).recordQuote("SKU-7", 5_000L);
verifyNoMoreInteractions(catalog, audit);
```

Trong trường hợp trên, lời gọi `catalog.unitPriceCents("SKU-7")` đã khớp stub và được tự động xem là verified theo strict-stubbing. Nếu `QuoteService` gọi thêm một phương thức chưa được verify/chưa được stub theo hợp đồng, `verifyNoMoreInteractions` có thể phát hiện.

**Không nhầm với `verifyNoInteractions`:** phương thức này vẫn phát hiện **bất kỳ** lời gọi thực tế nào trên mock, kể cả lời gọi đã khớp stub. Tự động verify không biến tương tác đã xảy ra thành “không có tương tác”.

Trong đa số test, `verifyNoMoreInteractions` **không cần thiết**. Nếu thêm một lần đọc catalog khác vẫn hợp lệ về nghiệp vụ, việc cấm mọi tương tác bổ sung khiến test dễ vỡ. Chỉ dùng khi ràng buộc “không có thêm lời gọi” thực sự thuộc hợp đồng cần bảo vệ.

## 9. Cấu hình strictness với `MockitoExtension`

Với JUnit Jupiter, cách phổ biến để có vòng đời mock và strictness rõ ràng là:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MyMockitoTest {
    // @Mock, @Captor và các @Test.
}
```

`@MockitoSettings` có thể áp dụng ở mức **class** và ở mức **phương thức test**, tùy mức cần điều chỉnh. Mức phương thức phù hợp nếu chỉ có một tình huống đặc biệt cần `WARN` hoặc `LENIENT`, trong khi phần còn lại của lớp vẫn strict.

Ví dụ:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MixedStrictnessExampleTest {
    @Mock PriceCatalog catalog;

    @Test
    void ordinaryCase() {
        // Dùng STRICT_STUBS theo cấu hình của lớp.
    }

    @Test
    @MockitoSettings(strictness = Strictness.WARN)
    void legacyCaseBeingMigrated() {
        // Chỉ test này chuyển sang WARN.
    }
}
```

Đây là đoạn code minh họa cách **chọn mức cấu hình**, không tạo stub thừa nên không cần cố tình làm test FAIL để chứng minh annotation hoạt động.

### Vì sao vòng đời quan trọng?

Việc phát hiện **unused stubbing** thường diễn ra khi Mockito hoàn tất một phiên kiểm thử được quản lý, không nhất thiết ngay lúc bạn khai báo `when(...)`. `MockitoExtension` chịu trách nhiệm khởi tạo mock và kiểm tra khi test hoàn tất.

Nếu chỉ viết `MockitoAnnotations.openMocks(this)` mà không quản lý phiên strictness tương ứng, đừng tự suy rằng mọi kiểm tra giống `MockitoExtension` sẽ tự diễn ra. Hãy dùng một cơ chế vòng đời nhất quán thay vì trộn nhiều cách khởi tạo mock trong cùng lớp test.

## 10. `MockitoSession`: kiểm soát vòng đời khi không dùng extension

Ở một framework test hoặc công cụ chạy đặc biệt không dùng `MockitoExtension`, Mockito cho phép quản lý một phiên với `MockitoSession`:

```java
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

final class ManualMockitoSessionExample {
    @Mock PriceCatalog catalog;

    void exercise() {
        MockitoSession session = Mockito.mockitoSession()
            .initMocks(this)
            .strictness(Strictness.STRICT_STUBS)
            .startMocking();

        try {
            Mockito.when(catalog.unitPriceCents("SKU-7"))
                .thenReturn(2_500L);

            long price = catalog.unitPriceCents("SKU-7");
            if (price != 2_500L) {
                throw new AssertionError("Unexpected price");
            }
        } finally {
            session.finishMocking();
        }
    }
}
```

`startMocking()` khởi tạo các annotation được khai báo và mở phiên. `finishMocking()` giúp Mockito kết thúc phiên và thực hiện những kiểm tra strictness tương ứng.

Nếu quản lý `MockitoSession` ở `@BeforeEach`/`@AfterEach`, hãy kết thúc phiên cho từng test; không giữ một session dùng chung qua nhiều test. Khi xử lý lỗi phức tạp, API còn cung cấp `finishMocking(Throwable)` để kết thúc với thông tin test thất bại, tránh làm lu mờ nguyên nhân gốc bởi kiểm tra strictness phát sinh sau đó. Với JUnit 5 thông thường, `MockitoExtension` giúp giảm nhu cầu tự quản lý các chi tiết này.

Lưu ý rằng ví dụ tự quản lý session là để minh họa **vòng đời**, không phải lý do chuyển mọi test khỏi JUnit extension.

## 11. Strictness không phải công tắc cho mọi hành vi Mockito

Cần tách bốn khái niệm dễ nhầm:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Test double** | Đối tượng nào đang thay phụ thuộc thật? | Mock, stub, fake hoặc spy |
| **Stubbing** | Mock phản hồi ra sao? | `when(catalog.unitPriceCents(...)).thenReturn(...)` |
| **Verification** | Tương tác đã xảy ra theo hợp đồng chưa? | `verify(audit).recordQuote(...)` |
| **Strictness** | Stubbing có dấu hiệu thừa hoặc sai đối số không? | `STRICT_STUBS`, `WARN`, `LENIENT` |

Đổi `STRICT_STUBS` sang `LENIENT` không biến một mock thành spy, không khiến phương thức `void` trả dữ liệu, không hợp thức hóa checked exception không được khai báo `throws` và cũng không khiến `verify` tự PASS nếu lời gọi chưa diễn ra.

Tương tự, một test `STRICT_STUBS` sạch cảnh báo vẫn có thể **PASS sai mục tiêu** nếu stub quá rộng:

```java
// Cẩn thận: bất kỳ SKU không null nào cũng nhận cùng một giá.
when(catalog.unitPriceCents(anyString())).thenReturn(2_500L);
```

Nếu yêu cầu nghiệp vụ đòi đúng `"SKU-7"`, lời gọi `"WRONG-SKU"` cũng khớp `anyString()` và strictness không thể cảnh báo mismatch đối số. Cần matcher chặt hơn (`eq(...)` hoặc giá trị cụ thể), assertion và verification phù hợp.

## 12. Chẩn đoán khi chuyển sang `STRICT_STUBS`

| Triệu chứng | Câu hỏi cần kiểm tra | Cách xử lý thường đúng |
|---|---|---|
| `UnnecessaryStubbingException` | Stub nào không có lời gọi dùng? | Xóa stub thừa hoặc chuyển setup vào test cần |
| `PotentialStubbingProblem` | SUT gọi đối số gì, test stub đối số gì? | Sửa SUT/test, matcher hoặc cấu hình nhiều stub rõ ràng |
| Test PASS ở `WARN` nhưng có hint | Có bỏ sót cảnh báo trên console/CI không? | Đọc, sửa và chuyển dần sang `STRICT_STUBS` |
| Test PASS ở `LENIENT` nhưng trả kết quả mặc định | Lời gọi thực tế có khớp stub không? | Thu hẹp leniency, kiểm tra đúng dữ liệu |
| `verifyNoMoreInteractions` FAIL | Có gọi thêm phương thức không thuộc verify? | Chỉ cấm tương tác bổ sung khi là hợp đồng |
| `InvalidUseOfMatchersException` | Có trộn `any...` với literal hay gọi matcher ngoài ngữ cảnh? | Dùng `eq(...)` cho đối số cần thiết; sửa cú pháp |
| Test fail vì stub trong `@BeforeEach` | Có nhiều test không dùng setup chung? | Chuyển stub sang test cụ thể |
| Test vẫn xanh dù SUT truyền sai ID | Stub dùng `anyString()` quá rộng? | Dùng đối số cụ thể và verify nếu ID thuộc hợp đồng |

Đừng xử lý lỗi strictness chỉ bằng cách giảm strictness rồi tuyên bố “đã sửa test”. Nếu sự cố bắt nguồn từ thiết kế fixture, thông thường **sửa fixture** cho hiệu quả dài hạn hơn.

## 13. Quy trình viết test ít dễ vỡ

1. **Tạo SUT thật**, dùng mock cho các phụ thuộc có side effect hoặc không xác định.
2. **Stub tối thiểu:** chỉ dữ liệu mà test cần để đi qua nhánh nghiệp vụ mong muốn.
3. **Dùng `STRICT_STUBS`** theo khả năng của framework; không thêm lenient để tránh viết assertion.
4. **Kiểm tra kết quả/trạng thái trước**, ví dụ tổng tiền `5_000L` hoặc ngoại lệ đúng loại.
5. **Verify tương tác có ý nghĩa**, ví dụ audit phải ghi đúng SKU và số tiền; tránh verify mọi helper.
6. **Nếu strictness báo lỗi, điều tra nguyên nhân**, kiểm tra đối số thực tế và những stub không được dùng.
7. **Chỉ nới strictness đúng chỗ**, kèm lý do có thể giải thích được trong review.
8. **Đảm bảo vòng đời độc lập** giữa các test: không chia sẻ session hoặc dữ liệu mock theo thứ tự chạy.

### Một thử nghiệm phát hiện test yếu

Trong `QuoteService.quote(...)`, tạm đổi:

```diff
- long unitPrice = catalog.unitPriceCents(sku);
+ long unitPrice = catalog.unitPriceCents("WRONG-SKU");
```

Với stub `"SKU-7"`, test đúng đắn phải thất bại: có thể vì mismatch strictness, vì đơn giá mặc định không hợp lệ, hoặc vì kết quả không như kỳ vọng. Nếu test dùng `anyString()` và chỉ assert `5_000L`, nó có thể **vẫn PASS**. Khi đó, hãy bổ sung kiểm tra đúng SKU ở ranh giới nếu đây là yêu cầu thật. Sau thử nghiệm, **khôi phục mã production đúng**.

Mục tiêu của strictness không phải bắt test phụ thuộc mọi chi tiết triển khai. Mục tiêu là giảm stub thừa, làm lộ sai lệch có ý nghĩa và giúp các test phản ánh chính xác hợp đồng hơn.

## 14. Tự kiểm tra kiến thức

**Câu 1.** Ở `STRICT_STUBS`, một test chỉ kiểm tra validation nhưng lại stub catalog không dùng có thể gặp lỗi gì?

**Đáp án:** `UnnecessaryStubbingException`, thường được phát hiện khi Mockito hoàn tất test. Cách sửa ưu tiên là xóa stub không dùng, không phải chuyển cả test thành lenient.

**Câu 2.** `WARN` có làm fail test chỉ vì unused stubbing không?

**Đáp án:** Thông thường không; nó báo gợi ý/cảnh báo khi tích hợp Mockito hỗ trợ. Nhưng assertion JUnit và các lỗi thông thường vẫn có thể khiến test FAIL.

**Câu 3.** `LENIENT` có bỏ qua `InvalidUseOfMatchersException` không?

**Đáp án:** Không. Lenient giảm kiểm tra strict stubbing, không thay đổi quy tắc dùng matcher của Mockito.

**Câu 4.** Muốn ngoại lệ strictness chỉ áp dụng cho một stubbing, nên dùng gì?

**Đáp án:** `lenient().when(mock.method(...)).thenReturn(value)`. Tránh chuyển toàn bộ test class sang `Strictness.LENIENT` nếu không cần.

**Câu 5.** Một lời gọi đã khớp stub trong `STRICT_STUBS` có cần `verify(...)` riêng chỉ để vượt qua `verifyNoMoreInteractions` không?

**Đáp án:** Không nhất thiết. Trong chế độ này, lời gọi khớp stub được xem là tự động verified cho mục đích `verifyNoMoreInteractions`. Vẫn có thể verify nếu việc kiểm tra tương tác là một hợp đồng quan trọng.

**Câu 6.** Vì sao `STRICT_STUBS` vẫn có thể cho phép test PASS sai khi stub `anyString()`?

**Đáp án:** Vì matcher quá rộng khiến lời gọi với SKU sai vẫn khớp stub, nên không có tín hiệu mismatch. Cần thiết kế assertion/verification phù hợp với yêu cầu nghiệp vụ.

**Câu 7.** Phương tiện phù hợp nhất để quản lý strictness trong test JUnit 5 thông thường là gì?

**Đáp án:** `@ExtendWith(MockitoExtension.class)`; dùng `@MockitoSettings(strictness = ...)` nếu cần chỉ định khác mặc định. Với môi trường không dùng extension, có thể quản lý phiên bằng `MockitoSession` và kết thúc phiên đúng cách.

### Ghi nhớ

- **`STRICT_STUBS`** giúp phát hiện stub thừa và một số stubbing argument mismatch, đồng thời tự ghi nhận lời gọi đã khớp stub cho `verifyNoMoreInteractions`.
- **`WARN`** ưu tiên **gợi ý/cảnh báo** thay vì làm test fail vì các vấn đề strictness; hiệu quả phụ thuộc việc đọc và xử lý cảnh báo.
- **`LENIENT`** bỏ qua kiểm tra strict-stubbing cho phạm vi cấu hình, nhưng **không** vô hiệu hóa assertion, verification hay các quy tắc dùng matcher.
- Trong JUnit 5, **`MockitoExtension` + `STRICT_STUBS`** là xuất phát điểm tốt. Xóa stub thừa và sửa mismatch trước khi dùng `lenient()`.
- **Strictness không thay thế kiểm thử nghiệp vụ**: giữ SUT thật, assert kết quả và verify các side effect quan trọng, tránh test dễ vỡ vì ràng buộc tương tác quá mức.
