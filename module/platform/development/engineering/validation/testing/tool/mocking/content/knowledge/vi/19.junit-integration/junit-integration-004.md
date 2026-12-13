# @ParameterizedTest với hành vi mock riêng cho từng bộ dữ liệu

## 1. Vì sao kiểm thử tham số hóa cần cấu hình mock theo từng lượt?

Một phương thức nghiệp vụ thường phải xử lý cùng một quy tắc cho nhiều bộ đầu vào: khách hàng cơ bản, khách hàng bạc, khách hàng vàng; đơn giá trị nhỏ, lớn hoặc rơi đúng điều kiện biên. Viết một phương thức `@Test` cho mỗi bộ có thể khiến test lặp lại nhiều bước sắp đặt và assertion giống nhau.

JUnit Jupiter cung cấp `@ParameterizedTest` để **chạy cùng một test method nhiều lần**, mỗi lần với một hàng dữ liệu riêng. Khi SUT phụ thuộc vào repository, cổng dịch vụ hay API ngoài, ta còn phải quyết định **mock sẽ trả gì hoặc ném lỗi gì ở mỗi lượt**.

Điểm cốt lõi của bài thuộc chương **Kết hợp JUnit**:

> Mỗi bộ dữ liệu đầu vào là một kịch bản test độc lập. Chỉ khai báo stubbing phù hợp **trong lượt chạy đó**; không mang phản hồi, invocation hoặc trạng thái của mock từ lượt trước sang lượt sau.

Ví dụ, cùng phương thức `quote(customerId, subtotalVnd)` có thể cần:

| Bộ dữ liệu | Phản hồi của dependency được mock | Kết quả SUT được mong đợi |
| --- | --- | --- |
| Khách hàng thường | `tierOf("U-BASIC") → BASIC` | Không giảm giá |
| Khách hàng bạc | `tierOf("U-SILVER") → SILVER` | Giảm 10% |
| Khách hàng vàng | `tierOf("U-GOLD") → GOLD` | Giảm 20% |
| Repository trả dữ liệu không hợp lệ | `tierOf(...) → null` | SUT từ chối phản hồi |
| Repository bị lỗi | `tierOf(...)` ném exception | SUT báo lỗi theo hợp đồng |

**Kết quả kỳ vọng** phải xuất phát từ yêu cầu nghiệp vụ, không tính lại bằng chính thuật toán đang kiểm thử. Trong bài, các expected total được ghi **thành số cụ thể** trong data source.

Sau bài này, bạn có thể:

1. Kết hợp `@ParameterizedTest`, `@MethodSource`, `Arguments` với `MockitoExtension`.
2. Dùng `thenReturn(...)` và `thenThrow(...)` riêng theo từng hàng, không stub thừa.
3. Hiểu vòng đời `@Mock` và `@BeforeEach` qua mỗi lượt parameterized test.
4. Tách nhóm kịch bản thành công, dependency lỗi và đầu vào không hợp lệ.
5. Chỉ dùng `verify(...)` khi tương tác quan trọng và tránh test dễ vỡ khi refactor.

## 2. Một parameterized test thực chất chạy như thế nào?

Giả sử nguồn dữ liệu cung cấp ba hàng A, B, C:

```mermaid
flowchart TD
    A["@MethodSource cung cấp các hàng A, B, C"] --> B["Lượt A: @BeforeEach và mock riêng"]
    A --> C["Lượt B: @BeforeEach và mock riêng"]
    A --> D["Lượt C: @BeforeEach và mock riêng"]
    B --> E["Stub A → Act A → Assert A → teardown"]
    C --> F["Stub B → Act B → Assert B → teardown"]
    D --> G["Stub C → Act C → Assert C → teardown"]
```

Với vòng đời mặc định `@TestInstance(PER_METHOD)` của JUnit Jupiter, mỗi lượt gọi parameterized test được thực thi như một lần test riêng: lifecycle callbacks chạy cho từng lượt, JUnit tạo test instance mới và `MockitoExtension` chuẩn bị mock theo lượt. Vì vậy, một hàng lỗi **không được để lại invocation hoặc stubbing** làm thay đổi hàng kế tiếp.

Các thành phần có vai trò khác nhau:

| Thành phần | Chức năng |
| --- | --- |
| `@ParameterizedTest` | Đánh dấu phương thức sẽ chạy nhiều lần với tham số do JUnit cung cấp |
| `@MethodSource("cases")` | Lấy nhiều bộ dữ liệu từ phương thức factory |
| `Stream<Arguments>` | Mỗi phần tử mô tả các giá trị của một lượt |
| `@ExtendWith(MockitoExtension.class)` | Chuẩn bị và quản lý mock/strict stubbing theo vòng đời |
| `@Mock` | Trường collaborator cần Mockito thay bằng mock |
| `@BeforeEach` | Tạo SUT cho **mỗi lượt**, tránh giữ trạng thái từ lượt khác |
| `when(...).thenReturn(...)` | Cấu hình phản hồi mock tương ứng hàng hiện tại |
| `assertEquals(...)` | Kiểm tra kết quả nghiệp vụ |
| `verify(...)` | Kiểm tra tương tác thật nếu hợp đồng cần |

Phương thức cung cấp dữ liệu của `@MethodSource` thường là `static`, trừ khi test class dùng vòng đời `PER_CLASS`. Nó nên chỉ tạo **dữ liệu kiểm thử**, không truy cập trường `@Mock` hay cố cấu hình Mockito ở giai đoạn tạo arguments.

## 3. Cấu hình tối thiểu cho JUnit và Mockito

Các ví dụ bên dưới dùng **Java 17, JUnit Jupiter 5 và Mockito 5**. Dự án cần có dependency cho JUnit Jupiter API/engine, module tham số hóa và Mockito extension:

```text
JUnit Jupiter:
  org.junit.jupiter:junit-jupiter
  org.junit.jupiter:junit-jupiter-params
Mockito:
  org.mockito:mockito-core
  org.mockito:mockito-junit-jupiter
```

Nếu dùng Gradle với bộ phiên bản được quản lý bởi dự án, hãy bảo đảm `testImplementation` đã khai báo những dependency tương ứng và task `test` sử dụng JUnit Platform:

```groovy
test {
    useJUnitPlatform()
}
```

Đây là **đoạn Gradle Groovy DSL minh họa cấu hình test**, không phải một file build đầy đủ. Phiên bản dependency cần tương thích với Java/Mockito/JUnit của codebase; không sao chép tùy ý một con số phiên bản từ ví dụ khác.

## 4. Thiết kế SUT: báo giá theo hạng khách hàng

Để tập trung vào việc mỗi hàng có **hành vi mock riêng**, ta tạo một SUT nhỏ, không dùng database hay dịch vụ thật.

Quy tắc nghiệp vụ giả định:

- `customerId` phải khác `null` và không được rỗng/blank.
- `subtotalVnd` phải là số dương.
- SUT hỏi `CustomerTierDirectory` hạng khách hàng hiện tại.
- Hạng `BASIC` giảm 0%, `SILVER` giảm 10%, `GOLD` giảm 20%.
- Tiền giảm tính bằng phép chia số nguyên, **bỏ phần lẻ VND**, rồi trừ khỏi subtotal.
- Nếu directory trả `null`, SUT báo `IllegalStateException`.
- Nếu directory ném lỗi, ví dụ này **không nuốt lỗi**; SUT để exception lan tới caller.

### 4.1. Enum và collaborator

Đặt hai khai báo sau vào hai file thuộc `src/main/java/com/example/discount/`:

```java
// CustomerTier.java
package com.example.discount;

public enum CustomerTier {
    BASIC,
    SILVER,
    GOLD
}
```

```java
// CustomerTierDirectory.java
package com.example.discount;

public interface CustomerTierDirectory {
    CustomerTier tierOf(String customerId);
}
```

`CustomerTierDirectory` là phụ thuộc bên ngoài của SUT. Với unit test, Mockito sẽ đóng vai một **stub** cấp hạng cho từng khách hàng thông qua cấu hình `when(...).thenReturn(...)`; khi cần, ta cũng có thể mô phỏng lỗi của directory bằng `thenThrow(...)`.

### 4.2. Lớp nghiệp vụ chạy thật

Đặt `src/main/java/com/example/discount/DiscountQuoteService.java`:

```java
package com.example.discount;

import java.util.Objects;

public final class DiscountQuoteService {
    private final CustomerTierDirectory directory;

    public DiscountQuoteService(CustomerTierDirectory directory) {
        this.directory = Objects.requireNonNull(directory, "directory");
    }

    public long payableVnd(String customerId, long subtotalVnd) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("subtotal must be positive");
        }

        CustomerTier tier = directory.tierOf(customerId);
        if (tier == null) {
            throw new IllegalStateException("tier lookup returned null");
        }

        int percent = switch (tier) {
            case BASIC -> 0;
            case SILVER -> 10;
            case GOLD -> 20;
        };

        long discountVnd =
                Math.multiplyExact(subtotalVnd, percent) / 100;
        return Math.subtractExact(subtotalVnd, discountVnd);
    }
}
```

`Math.multiplyExact(...)` giúp báo lỗi nếu phép nhân vượt phạm vi `long`, thay vì âm thầm overflow. Trong ví dụ, expected theo số VND được xác định độc lập từ bảng điều kiện. Vì logic giảm giá nằm trong SUT, **không dùng `thenAnswer(...)` để tái tạo toàn bộ thuật toán giảm giá trong mock**.

## 5. Test tham số hóa hoàn chỉnh: mỗi hàng có `thenReturn` riêng

Tạo `src/test/java/com/example/discount/DiscountQuoteServiceTest.java`:

```java
package com.example.discount;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DiscountQuoteServiceTest {
    @Mock CustomerTierDirectory directory;

    private DiscountQuoteService service;

    @BeforeEach
    void setUp() {
        // @BeforeEach chạy cho TỪNG lượt @ParameterizedTest.
        service = new DiscountQuoteService(directory);
    }

    static Stream<Arguments> discountCases() {
        return Stream.of(
                Arguments.of(
                        "BASIC giữ nguyên tổng",
                        "U-BASIC", 200_000L,
                        CustomerTier.BASIC, 200_000L),
                Arguments.of(
                        "SILVER giảm 10%",
                        "U-SILVER", 300_000L,
                        CustomerTier.SILVER, 270_000L),
                Arguments.of(
                        "GOLD giảm 20%",
                        "U-GOLD", 250_000L,
                        CustomerTier.GOLD, 200_000L),
                Arguments.of(
                        "GOLD làm tròn phần VND lẻ",
                        "U-GOLD-EDGE", 199_999L,
                        CustomerTier.GOLD, 160_000L),
                Arguments.of(
                        "SILVER với subtotal lẻ",
                        "U-SILVER-EDGE", 100_001L,
                        CustomerTier.SILVER, 90_001L)
        );
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("discountCases")
    void calculatesTotalUsingTierReturnedForThisCase(
            String caseName,
            String customerId,
            long subtotalVnd,
            CustomerTier tier,
            long expectedVnd) {

        // Arrange: stub RIÊNG cho bộ dữ liệu đang chạy.
        when(directory.tierOf(customerId)).thenReturn(tier);

        // Act: SUT chạy logic tính giảm giá thật.
        long actualVnd = service.payableVnd(customerId, subtotalVnd);

        // Assert: expected là dữ liệu độc lập, không gọi lại thuật toán SUT.
        assertEquals(expectedVnd, actualVnd, caseName);

        // Vì xác định đúng khách hàng là yêu cầu quan trọng,
        // có thể kiểm chứng ID đã được truyền tới directory.
        verify(directory).tierOf(customerId);
    }

    @ParameterizedTest(name = "[{index}] subtotal={0}")
    @ValueSource(longs = {0L, -1L, -50L})
    void rejectsNonPositiveSubtotalWithoutConsultingDirectory(
            long subtotalVnd) {

        assertThrows(IllegalArgumentException.class,
                () -> service.payableVnd("U-BASIC", subtotalVnd));
        verifyNoInteractions(directory);
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t"})
    void rejectsBlankCustomerIdWithoutConsultingDirectory(
            String customerId) {

        assertThrows(IllegalArgumentException.class,
                () -> service.payableVnd(customerId, 200_000L));
        verifyNoInteractions(directory);
    }

    @Test
    void rejectsMissingTierReturnedByDirectory() {
        when(directory.tierOf("U-NO-TIER")).thenReturn(null);

        assertThrows(IllegalStateException.class,
                () -> service.payableVnd("U-NO-TIER", 200_000L));
    }
}
```

Tính toán kỳ vọng được xác định trước cho mỗi hàng:

| Hàng | Subtotal | Tier mà mock trả | Tiền giảm dự kiến | Kết quả cần assert |
| --- | ---: | --- | ---: | ---: |
| BASIC | 200.000 | BASIC | 0 | 200.000 |
| SILVER | 300.000 | SILVER | 30.000 | 270.000 |
| GOLD | 250.000 | GOLD | 50.000 | 200.000 |
| GOLD — điều kiện biên | 199.999 | GOLD | 39.999 | 160.000 |
| SILVER — điều kiện biên | 100.001 | SILVER | 10.000 | 90.001 |

**Tại sao cấu hình mock đặt trong method test thay vì `discountCases()`?** Nguồn dữ liệu chỉ diễn đạt **đầu vào, phản hồi mock mong muốn và expected output**. Mỗi lượt test tự stub đúng `customerId` đang được dùng, chạy SUT và assert. Điều đó giữ các kịch bản độc lập, đồng thời cho phép Mockito phát hiện mismatch và stub không dùng.

`caseName` chỉ dùng để đặt tên lượt và bổ sung thông báo assertion; nó không cần được chuyển vào collaborator. Tên lượt như `[3] GOLD giảm 20%` giúp nhìn rõ hàng lỗi khi JUnit báo cáo test đỏ.

## 6. Có thể mô phỏng các hành vi mock khác nhau như thế nào?

Không phải bộ dữ liệu nào cũng phải dùng `thenReturn(...)`. Khi phụ thuộc có thể trả giá trị, trả `null` hoặc ném exception, ta có thể mô tả kiểu phản hồi thành một enum để tập trung vào cách lựa chọn **hành vi riêng cho lượt đang chạy**.

### 6.1. Dùng `@MethodSource` để chọn `thenReturn` hoặc `thenThrow`

Đây là ví dụ **mở rộng** cho class test ở mục 5; chèn thêm enum, phương thức dữ liệu và test method vào bên trong class đó:

```java
enum LookupOutcome {
    RETURNS_NULL,
    THROWS_EXCEPTION
}

static Stream<Arguments> failingLookupCases() {
    return Stream.of(
            Arguments.of(
                    "directory trả null",
                    "U-MISSING", LookupOutcome.RETURNS_NULL),
            Arguments.of(
                    "directory gặp lỗi kết nối",
                    "U-OFFLINE", LookupOutcome.THROWS_EXCEPTION)
    );
}

@ParameterizedTest(name = "[{index}] {0}")
@MethodSource("failingLookupCases")
void reportsInvalidOrFailedTierLookup(
        String caseName,
        String customerId,
        LookupOutcome outcome) {

    if (outcome == LookupOutcome.RETURNS_NULL) {
        when(directory.tierOf(customerId)).thenReturn(null);
    } else {
        when(directory.tierOf(customerId))
                .thenThrow(new IllegalStateException(
                        "Tier directory unavailable"));
    }

    assertThrows(IllegalStateException.class,
            () -> service.payableVnd(customerId, 200_000L),
            caseName);

    verify(directory).tierOf(customerId);
}
```

Với hàng đầu, phương thức thật `payableVnd(...)` tự phát hiện tier `null` và ném `IllegalStateException`. Với hàng thứ hai, exception do chính mock ném tại thời điểm SUT gọi directory và được truyền tiếp cho caller.

Hai kịch bản cùng kỳ vọng **loại exception**, nhưng **nguồn gốc lỗi khác nhau**. Nếu yêu cầu nghiệp vụ sau này quy định phải bọc exception hạ tầng thành một loại lỗi riêng, nên tách chúng thành hai test hoặc cập nhật expected exception theo hợp đồng. Không gom quá nhiều loại lỗi không liên quan vào một switch khổng lồ chỉ để giảm số test method.

### 6.2. Không cần stub khi SUT phải dừng trước dependency

Ở hai parameterized test kiểm tra ID trống và subtotal không dương, ta **không khai báo bất kỳ stubbing nào**. Theo quy tắc SUT, validation diễn ra trước khi hỏi directory.

```java
assertThrows(IllegalArgumentException.class,
        () -> service.payableVnd(" ", 100_000L));
verifyNoInteractions(directory);
```

Nếu đặt `when(directory.tierOf(...)).thenReturn(...)` trong `@BeforeEach`, các lượt validation sẽ không dùng stub đó; với `MockitoExtension` và chế độ strict mặc định, test có thể thất bại vì `UnnecessaryStubbingException`. **Xóa stub không cần thiết là cách sửa đúng**, không phải bật `lenient()` cho toàn bộ suite.

## 7. Một cách khác: `@CsvSource` cho hàng dữ liệu đơn giản

Khi tất cả tham số là literal dễ biểu diễn trong CSV, có thể dùng `@CsvSource`. JUnit Jupiter tự chuyển chuỗi tier sang enum:

```java
import org.junit.jupiter.params.provider.CsvSource;

@ParameterizedTest(name = "[{index}] {0} subtotal={1}")
@CsvSource({
        "U-BASIC, 200000, BASIC, 200000",
        "U-SILVER, 300000, SILVER, 270000",
        "U-GOLD, 250000, GOLD, 200000"
})
void quotesWithCsvSource(
        String customerId,
        long subtotalVnd,
        CustomerTier tier,
        long expectedVnd) {

    when(directory.tierOf(customerId)).thenReturn(tier);
    assertEquals(expectedVnd,
            service.payableVnd(customerId, subtotalVnd));
}
```

Đoạn này là **một cách viết thay thế** phương thức ở mục 5 (nằm trong class có `@Mock directory` và `service` từ `@BeforeEach`), không phải yêu cầu triển khai thêm toàn bộ cùng một ma trận test.

So sánh cách chọn nguồn dữ liệu:

| Nguồn | Điểm mạnh | Phù hợp khi |
| --- | --- | --- |
| `@CsvSource` | Ngắn, dễ nhìn khi chỉ có literal đơn giản | String, số, enum và expected cơ bản |
| `@ValueSource` | Ngắn cho một tham số primitive/String | Các số lượng không hợp lệ, một danh sách ID |
| `@NullAndEmptySource` | Bao quát `null`/rỗng cho kiểu hỗ trợ | Validation trường String/collection |
| `@MethodSource` | Có thể tạo enum, object và dữ liệu nhiều cột phức tạp | Nhiều bộ dữ liệu, nhiều hành vi mock, expected khác nhau |

Lưu ý `@CsvSource` dùng quy tắc phân tích CSV, dấu nháy, dấu phẩy và giá trị rỗng; nếu dữ liệu có nhiều chuỗi đặc biệt hoặc object phức tạp, `@MethodSource` thường rõ và an toàn hơn.

## 8. Vòng đời mock qua từng lượt parameterized test

### 8.1. `MockitoExtension` và `@BeforeEach` hoạt động theo mỗi invocation

Với cấu hình thông thường:

```java
@ExtendWith(MockitoExtension.class)
class DiscountQuoteServiceTest {
    @Mock CustomerTierDirectory directory;
    DiscountQuoteService service;

    @BeforeEach
    void setUp() {
        service = new DiscountQuoteService(directory);
    }
}
```

JUnit gọi `setUp()` cho **mỗi lần thực thi** `@ParameterizedTest`. MockitoExtension quản lý việc khởi tạo/giải phóng mock cho lượt đó. Thông thường, các lượt không chia sẻ stubbing hoặc lịch sử invocation của nhau.

Không nên viết:

```java
static CustomerTierDirectory sharedDirectory =
        Mockito.mock(CustomerTierDirectory.class);
```

rồi cho các lượt parameterized test dùng chung mock tĩnh và thay `when(...)` liên tục. Điều đó đặc biệt nguy hiểm khi JUnit chạy song song: các lượt có thể chồng stubbing, invocation và verification của nhau.

Nếu test class được cấu hình `@TestInstance(PER_CLASS)`, **instance test được tái sử dụng**, nên các trường thông thường của class có thể giữ trạng thái giữa các lượt. MockitoExtension vẫn có vòng đời callback cho từng lượt, nhưng đừng dựa vào giả định mọi trường tự được reset. Tránh để SUT hoặc danh sách mutable dùng chung mà không được khởi tạo lại.

### 8.2. Không cần `Mockito.reset(...)` trước mỗi hàng

Một phản xạ dễ gây rối là:

```java
// Không cần trong mẫu đang dùng MockitoExtension và per-method lifecycle.
reset(directory);
```

Thay vì reset cùng một mock dùng lại, hãy giữ mỗi lượt độc lập theo thiết kế vòng đời test. `reset(...)` có thể xóa stubbing/interaction mà bạn vừa định kiểm tra và che khuất vấn đề chia sẻ trạng thái. Nếu thực sự buộc phải dùng instance chung vì framework khác, cần quản lý quyền sở hữu và đồng bộ hóa một cách minh bạch; với JUnit Jupiter bình thường, hãy tránh.

### 8.3. Strict stubbing kiểm tra từng lượt, không phải toàn bảng chung

Khi dùng `MockitoExtension` (thường ở chế độ `STRICT_STUBS`), một hàng có stub không được sử dụng có thể bị đánh dấu lỗi. Ngay cả khi bốn hàng khác chạy đúng, **lượt cụ thể bị lỗi sẽ có tên/arguments riêng** trong báo cáo.

Ví dụ, dữ liệu `U-GOLD` được cấp trong hàng A nhưng SUT gọi `tierOf("U-SILVER")` do bug, stubbing chính xác có thể không khớp và test bị lỗi. Đừng đổi sang `anyString()` chỉ để cho mọi hàng pass; việc truyền **đúng customerId** chính là ranh giới nghiệp vụ quan trọng ở đây.

## 9. Dùng `verify(...)` vừa đủ

Trong test thành công, assertion quan trọng nhất là:

```java
assertEquals(expectedVnd,
        service.payableVnd(customerId, subtotalVnd));
```

Ta có thể thêm:

```java
verify(directory).tierOf(customerId);
```

để bảo đảm SUT hỏi đúng **mã khách hàng đang tính giá**; đây là một tương tác có ý nghĩa vì lấy tier của người khác là lỗi nghiệp vụ. Tuy nhiên, không cần tự động thêm:

```java
verifyNoMoreInteractions(directory);
```

cho tất cả các lượt, nếu hợp đồng không cấm việc tra thêm metadata/đồng bộ cache trong tương lai. `verifyNoMoreInteractions` sẽ làm test gắn chặt hơn với cấu trúc lời gọi nội bộ.

`verifyNoInteractions(directory)` ở các lượt đầu vào không hợp lệ là trường hợp có ý nghĩa khác: hợp đồng quy định phải **từ chối trước khi truy cập dependency**. Vì vậy, kiểm chứng không có tương tác được giữ lại có chủ đích.

Không dùng `verify(directory, times(1))` chỉ vì có một `thenReturn`; **stubbing không phải một lời xác minh**. `verify(mock).method(...)` mặc định đã tương đương đúng một lần nếu số lần thực sự thuộc hợp đồng.

## 10. Tránh các anti-pattern khi parametrized test với mock

| Anti-pattern | Vì sao nguy hiểm | Cách làm tốt hơn |
| --- | --- | --- |
| Stub tất cả hạng khách hàng trong `@BeforeEach` | Nhiều lượt không dùng các stub còn lại | Chỉ stub tier thuộc hàng hiện tại |
| Tạo một mock `static` và dùng chung cho tất cả các hàng | Dễ lẫn stubbing/invocation và xung đột khi chạy song song | `@Mock` với `MockitoExtension` theo lượt |
| Dùng `Mockito.reset(...)` ở đầu/cuối mỗi lượt | Che cấu hình sai, gây khó hiểu về lifecycle | Tạo fixture mới mỗi lần |
| Tạo mock/thenReturn bên trong `@MethodSource` | Data factory vừa chuẩn bị data vừa có side effect, khó bảo đảm lifecycle | Method source chỉ trả data, stub trong test method |
| Tính `expected` bằng cùng công thức với SUT | Có thể nhân đôi bug và test vẫn xanh | Lưu expected cụ thể dựa trên yêu cầu |
| Dùng `anyString()` cho mọi hàng dù ID quan trọng | Che lỗi truyền sai customerId | Stub theo `customerId` thực của hàng |
| Gộp success, exception và validation vào switch lớn | Một test method khó đọc, thiếu thông tin lỗi | Nhóm theo hợp đồng; dùng method source riêng |
| Chuyển tất cả stubbing sang `lenient()` | Bỏ qua cảnh báo stubbing thừa/mismatch | Sửa setup, chỉ dùng leniency có lý do |
| `verifyNoMoreInteractions` trên mọi mock và mọi hàng | Test đỏ khi refactor không đổi kết quả | Chỉ verify tương tác quan trọng |
| Giả định thứ tự các hàng là trạng thái nghiệp vụ | Parameterized test không phải một chuỗi workflow | Mỗi hàng tự chuẩn bị dữ liệu và tự assert |
| Đặt tên lượt không rõ ràng | Báo cáo test chỉ cho biết index, khó chẩn đoán | Dùng `@ParameterizedTest(name=...)` và nhãn hàng |

### Phân biệt test một hành vi với test nhiều hành vi

Một `@ParameterizedTest` tốt có cấu trúc assertion giống nhau, nhưng dữ liệu hoặc phản hồi mock khác nhau. Nếu có một hàng cần assert giá trị, hàng khác cần `assertThrows`, hàng thứ ba cần `ArgumentCaptor` với cấu trúc hoàn toàn khác, có thể đây là **ba hành vi khác nhau**, nên chia ra các test parameterized hoặc `@Test` riêng.

Số lượng phương thức test ít hơn **không phải mục tiêu tự thân**. Mục tiêu là giảm lặp lại mà vẫn mô tả được hành vi một cách độc lập, rõ ràng và dễ chẩn đoán.

## 11. Xử lý tình huống biên và nguồn dữ liệu có nhiều biến thể

### 11.1. Kiểm tra đủ hạng và điểm làm tròn

Hàng `GOLD` với subtotal `199_999L` là một ví dụ điều kiện biên có giá trị: theo quy tắc làm tròn bỏ phần lẻ VND, tiền giảm là `39_999` và tổng còn `160_000`. Nếu code vô tình làm tròn *lên*, test có thể phát hiện chênh lệch 1 VND.

Đối với số tiền rất lớn, `Math.multiplyExact` có thể ném `ArithmeticException`. Có thể thêm một test riêng nếu chính sách sản phẩm cần thông báo lỗi cụ thể khi vượt phạm vi. Không gom trường hợp overflow vào nhóm “tính tổng thành công” chỉ để dùng chung source.

### 11.2. Dữ liệu phức tạp nên dùng record hoặc object case

Khi dữ liệu có nhiều cột, có thể nhóm thành record:

```java
record DiscountCase(
        String label,
        String customerId,
        long subtotalVnd,
        CustomerTier tierToReturn,
        long expectedTotalVnd) {}
```

Khi đó `@MethodSource` có thể trả `Stream<DiscountCase>` cho một tham số `DiscountCase scenario`, và phương thức test đọc các field theo tên. Với ví dụ chỉ năm cột, `Stream<Arguments>` đủ dễ hiểu; record hữu ích khi số trường lớn hoặc có nhiều bộ test tái sử dụng chung cấu trúc dữ liệu.

Nếu dùng record, chỉ coi nó là **dữ liệu test bất biến**, không gắn mock hoặc mutable cache vào trong record rồi dùng chung giữa các lượt.

### 11.3. Mock trả exception theo dữ liệu

Khi cần kiểm tra nhiều thông điệp lỗi từ collaborator, `thenThrow(new IllegalStateException(...))` có thể đặt ngay trong test method ứng với hàng đó. Mỗi lượt nên tạo exception phù hợp, không dùng một object exception mutable/có stack trace từ lượt trước nếu việc chẩn đoán lỗi yêu cầu tính độc lập.

Nếu SUT định nghĩa chính sách retry, cần bổ sung expected số lần gọi một cách có căn cứ và mô phỏng chuỗi phản hồi rõ ràng. Nhưng **không kiểm tra số lượt retry** chỉ vì triển khai hiện tại dùng vòng lặp; điều đó có thể làm test mong manh khi tối ưu.

## 12. Bài tập thực hành

1. **Tạo ma trận ba tier.** Viết `@MethodSource` trả ba hàng `BASIC`/`SILVER`/`GOLD`, mỗi hàng có ID, subtotal, tier mock và expected total. Dùng `thenReturn(tier)` bên trong test method để từng hàng có stubbing riêng.
2. **Thêm điều kiện biên.** Bổ sung hàng `GOLD, 199_999L → 160_000L`; cố ý sửa SUT thành làm tròn lên và xem hàng nào phát hiện lỗi.
3. **Thử sai customerId.** Stub đúng `U-GOLD` nhưng sửa SUT thành luôn gọi `tierOf("U-BASIC")`. Quan sát kết quả và giải thích vì sao không nên đổi matcher thành `anyString()` để che sai.
4. **Kịch bản collaborator lỗi.** Dùng `@MethodSource` cho hai hàng: trả `null` và `thenThrow(...)`. Mô tả điểm chung và khác nhau giữa lỗi do SUT phát hiện với lỗi do dependency ném.
5. **Validation không dùng mock.** Dùng `@NullAndEmptySource` và `@ValueSource(strings={" "})` để bảo đảm ID null/rỗng/blank bị chặn trước khi hỏi directory. Không stub trong các lượt đó; dùng `verifyNoInteractions` khi quy tắc yêu cầu.
6. **Sửa setup dùng chung.** Tạo stub `when(directory.tierOf("U-GOLD")).thenReturn(GOLD)` trong `@BeforeEach` rồi chạy tất cả các lượt. Giải thích cảnh báo `UnnecessaryStubbingException`; chuyển stub về test method để sửa.
7. **Chọn nguồn dữ liệu.** Viết lại ba hàng thành công bằng `@CsvSource` và nêu lý do vẫn chọn `@MethodSource` cho nhóm có enum kết quả giả lập, exception, object phức tạp.
8. **Thử refactor an toàn.** Đổi cách SUT tính tỷ lệ giảm nhưng giữ nguyên đầu ra và hợp đồng tra tier. Xác định những `verify(...)` nào thực sự cần giữ.

### Checklist trước khi kết thúc

- [ ] Tôi phân biệt test method với **mỗi lượt thực thi** do `@ParameterizedTest` tạo.
- [ ] Tôi giữ `@MethodSource` chỉ chứa dữ liệu, không cấu hình mock tại đó.
- [ ] Tôi dùng `@Mock` và `MockitoExtension` để tạo mock độc lập theo vòng đời test.
- [ ] Tôi khai báo `thenReturn/thenThrow` cho **hàng hiện tại**, không stub mọi kịch bản trong `@BeforeEach`.
- [ ] Tôi đặt giá trị expected độc lập với thuật toán đang kiểm thử.
- [ ] Tôi dùng `@NullAndEmptySource`/`@ValueSource` cho validation và không stub dependency không được gọi.
- [ ] Tôi hiểu tại sao strict stubs có thể báo lỗi ở một lượt riêng.
- [ ] Tôi không dùng `reset`, shared mock tĩnh hoặc `lenient` để che thiết kế test kém.
- [ ] Tôi chỉ xác minh tương tác theo hợp đồng, tránh kiểm tra mọi chi tiết thực thi.

**Ghi nhớ:** `@ParameterizedTest` là cách chạy **một hành vi kiểm thử qua nhiều bộ dữ liệu độc lập**. Kết hợp nó với Mockito hiệu quả nhất khi mỗi lượt có mock/lifecycle rõ ràng, stub phản hồi riêng cho đúng hàng, expected value xác định độc lập và verification vừa đủ. Giữ data source đơn giản, kiểm soát strict stubbing và tránh trạng thái dùng chung sẽ giúp test chính xác, dễ đọc và bền khi refactor.
